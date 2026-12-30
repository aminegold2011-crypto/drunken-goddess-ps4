#!/usr/bin/env python3
"""Placeholder / legacy-5x7 fallback audit for the p88 real host UI path.

Task p88 requires the host UI screenshots to be produced from the real
converted assets (real layouts, real textures, real baked font atlas) with no
placeholder blocks and no embedded 5x7 bitmap fallback glyphs.  This tool
audits that claim from two independent sides:

1. **Rendered frame sidecars** - every ``dg_ui_real_flow_demo`` sidecar JSON in
   a frames directory is inspected: scenario/variant naming, viewport,
   ``last_errors``, ``unresolved_resources`` and every ``stats`` counter
   (``placeholders``, ``unresolved``, ``upload_failures``,
   ``glyph_page_failures``, ``glyph_quads_skipped``,
   ``unresolved_sprite_brushes`` must all be 0).  ``text_missing_glyphs`` /
   ``text_replacement_glyphs`` / ``text_missing_boxes`` are recorded per frame
   so real font-atlas gaps stay visible instead of being hidden.  Movie /
   material / sprite brush counts and their logical ``/Game/...`` resource keys
   are listed because movie and material brushes are counted and skipped (not
   drawn) by ``RealScreenRenderer``.  Each frame also gets a host-independent
   canonical sidecar SHA-256 (the absolute ``bindings`` path is normalised)
   plus the PNG SHA-256, so the frame set can be compared across agents/VMs
   whose sidecars embed different repository paths.
2. **Real-path source audit** - the real host UI renderer sources
   (``src/ui/real/*``, ``src/ui/flow/*`` and ``src/ui/demo/real_flow_demo.cpp``)
   are scanned to prove they never reference the embedded 5x7 bitmap fallback
   (``bitmap_fallback_font``, ``bitmap_font::``, ``via_bitmap``, legacy
   ``FontStack`` / ``GlyphAtlas`` / their headers) and that
   ``RealScreenRenderer::Stats::placeholder_quads`` is declared 0 and never
   written.  Legacy files (``src/ui/font_stack.cpp``, ``src/ui/glyph_atlas.cpp``,
   ``src/ui/bitmap_fallback_font.*``) are still inventoried honestly: they are
   the old clean-room path handled by task p90 and are not reachable from the
   real renderer.

Nothing is invented and no host path is written into the evidence JSON.  All
output is derived deterministically from the sidecars and source tree.

Examples (run from the repository root)::

    python tools/ui/p88_placeholder_audit.py --frames C:/dgps4-cache/p88/port_frames_a42_final ^
        --evidence analysis/ui/runtime/p88_agent42_placeholder_audit.json --require-triplets

    python tools/ui/p88_placeholder_audit.py --frames C:/dgps4-cache/p88/port_frames_final ^
        --forbid-missing-glyphs
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.p88_placeholder_audit/1"
GENERATOR = "tools/ui/p88_placeholder_audit.py"
DEFAULT_EVIDENCE = "analysis/ui/runtime/p88_agent42_placeholder_audit.json"
CANONICAL_BINDINGS = "analysis/ui/runtime/p18_flow_bindings.json"

# Stats that must be zero in every sidecar: a non-zero value means the real
# renderer either drew a placeholder, skipped a real resource, or failed a
# texture/glyph upload.
ZERO_REQUIRED_STATS = (
    "placeholders",
    "unresolved",
    "upload_failures",
    "glyph_page_failures",
    "glyph_quads_skipped",
    "unresolved_sprite_brushes",
)

# Font-atlas gap counters kept visible as residuals (not placeholders: the
# real baked face's replacement glyph / .notdef box is drawn and counted).
MISSING_GLYPH_STATS = (
    "text_missing_glyphs",
    "text_replacement_glyphs",
    "text_missing_boxes",
)

VARIANTS = ("default", "black", "white")

# Real host UI renderer path (the code that produces the p88 frames).
REAL_PATH_GLOBS = (
    "src/ui/real/*.cpp",
    "src/ui/real/*.h",
    "src/ui/flow/*.cpp",
    "src/ui/flow/*.h",
    "src/ui/demo/real_flow_demo.cpp",
)

# Symbols/types that belong exclusively to the legacy 5x7 bitmap fallback or
# the legacy ScreenRenderer/FontStack/GlyphAtlas path.
LEGACY_REFERENCE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("bitmap_fallback_font", re.compile(r"bitmap_fallback_font")),
    ("bitmap_font", re.compile(r"\bbitmap_font\b")),
    ("via_bitmap", re.compile(r"\bvia_bitmap\b")),
    ("FontStack", re.compile(r"(?<!Real)\bFontStack\b")),
    ("GlyphAtlas", re.compile(r"\bGlyphAtlas\b")),
)

FORBIDDEN_INCLUDE_PATTERN = re.compile(
    r'#\s*include\s*[<"](?:ui/)?(?:font_stack|glyph_atlas|bitmap_fallback_font)\.h[>"]'
)

# Any write to placeholder_quads in the real renderer (other than the `= 0`
# declaration in the header) would break the "always 0" invariant.
PLACEHOLDER_WRITE_PATTERN = re.compile(r"placeholder_quads\s*(\+\+|--|\+=|-=|=)(?!=)")
PLACEHOLDER_DECL_PATTERN = re.compile(r"placeholder_quads\s*=\s*0\s*;")

LEGACY_FILES = (
    "src/ui/bitmap_fallback_font.h",
    "src/ui/bitmap_fallback_font.cpp",
    "src/ui/font_stack.cpp",
    "src/ui/glyph_atlas.cpp",
)
LEGACY_REFERENCE_SCAN = (
    "src/ui/bitmap_fallback_font.h",
    "src/ui/bitmap_fallback_font.cpp",
    "src/ui/font_stack.cpp",
    "src/ui/glyph_atlas.cpp",
)
LEGACY_TOKEN_PATTERN = re.compile(r"bitmap_fallback_font|bitmap_font::|via_bitmap")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_sidecar_sha256(doc: Dict[str, Any]) -> str:
    """Hash a sidecar with the host-specific absolute ``bindings`` path normalised."""
    canon = dict(doc)
    if "bindings" in canon:
        canon["bindings"] = CANONICAL_BINDINGS
    payload = json.dumps(
        canon, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return sha256_bytes(payload)


def parse_frame_stem(stem: str, scenario: Any) -> Tuple[str, str, Optional[str]]:
    """Return ``(base_scenario, variant, error)`` for a sidecar filename stem."""
    if not isinstance(scenario, str) or not scenario:
        return stem, "default", "sidecar has no scenario name"
    for variant in ("black", "white"):
        candidate = scenario + "_" + variant
        if stem == candidate:
            return scenario, variant, None
    if stem == scenario:
        return scenario, "default", None
    return scenario, "default", (
        "sidecar filename stem %r does not match scenario %r (+ _black/_white)"
        % (stem, scenario)
    )


def _sorted_unique(values: Iterable[str]) -> List[str]:
    return sorted({v for v in values if isinstance(v, str) and v})


def audit_frames(frames_dir: Path, require_triplets: bool) -> Dict[str, Any]:
    sidecar_paths = sorted(frames_dir.glob("*.json"))
    violations: List[str] = []
    warnings: List[str] = []
    sidecars: List[Dict[str, Any]] = []
    scenario_rows: Dict[str, Dict[str, Any]] = {}
    variant_presence: Dict[str, set] = {}
    viewports: set = set()
    stats_totals: Dict[str, float] = {}
    missing_glyph_frames: List[Dict[str, Any]] = []
    brush_resources = {"video": [], "material": [], "sprite": []}
    unresolved_resources: List[str] = []
    png_manifest_lines: List[str] = []
    sidecar_manifest_lines: List[str] = []

    if not sidecar_paths:
        violations.append("no sidecar JSON files found in frames directory")

    for json_path in sidecar_paths:
        frame_name = json_path.stem
        try:
            doc = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001 - reported as a violation
            violations.append("frame %s: sidecar unreadable: %s" % (frame_name, exc))
            continue
        if not isinstance(doc, dict):
            violations.append("frame %s: sidecar is not a JSON object" % frame_name)
            continue

        scenario = doc.get("scenario")
        base, variant, name_error = parse_frame_stem(frame_name, scenario)
        if name_error is not None:
            violations.append("frame %s: %s" % (frame_name, name_error))
        variant_presence.setdefault(base, set()).add(variant)

        viewport = doc.get("viewport")
        if (
            not isinstance(viewport, list)
            or len(viewport) != 2
            or not all(isinstance(v, int) and v > 0 for v in viewport)
        ):
            violations.append("frame %s: invalid viewport %r" % (frame_name, viewport))
        else:
            viewports.add((viewport[0], viewport[1]))
            # width/height are optional sidecar keys; when present they must
            # agree with the viewport.
            if "width" in doc and doc.get("width") != viewport[0]:
                violations.append(
                    "frame %s: width %r disagrees with viewport %r"
                    % (frame_name, doc.get("width"), viewport)
                )
            if "height" in doc and doc.get("height") != viewport[1]:
                violations.append(
                    "frame %s: height %r disagrees with viewport %r"
                    % (frame_name, doc.get("height"), viewport)
                )

        last_errors = doc.get("last_errors")
        if last_errors:
            violations.append("frame %s: last_errors non-empty: %r" % (frame_name, last_errors))

        stats = doc.get("stats")
        if not isinstance(stats, dict):
            violations.append("frame %s: missing stats object" % frame_name)
            stats = {}
        for key, value in sorted(stats.items()):
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                stats_totals[key] = stats_totals.get(key, 0) + value

        for key in ZERO_REQUIRED_STATS:
            value = stats.get(key, 0)
            if isinstance(value, (int, float)) and value:
                violations.append("frame %s: %s=%s (must be 0)" % (frame_name, key, value))

        unresolved = doc.get("unresolved_resources")
        if unresolved is None:
            unresolved = []
        if not isinstance(unresolved, list):
            violations.append("frame %s: unresolved_resources is not a list" % frame_name)
            unresolved = []
        if unresolved:
            violations.append(
                "frame %s: unresolved_resources=%r" % (frame_name, sorted(map(str, unresolved)))
            )
        unresolved_resources.extend(str(v) for v in unresolved)

        font_info = doc.get("fonts")
        if isinstance(font_info, dict):
            if font_info.get("page_failures", 0):
                violations.append(
                    "frame %s: font page_failures=%s" % (frame_name, font_info.get("page_failures"))
                )
        library = doc.get("library")
        if isinstance(library, dict):
            for key in ("decode_failures", "read_failures", "upload_failures", "lookup_misses"):
                if library.get(key, 0):
                    violations.append("frame %s: library %s=%s" % (frame_name, key, library.get(key)))

        video_res = [str(v) for v in (doc.get("video_brush_resources") or [])]
        material_res = [str(v) for v in (doc.get("material_brush_resources") or [])]
        sprite_res = [str(v) for v in (doc.get("sprite_brush_resources") or [])]
        brush_resources["video"].extend(video_res)
        brush_resources["material"].extend(material_res)
        brush_resources["sprite"].extend(sprite_res)

        png_path = json_path.with_suffix(".png")
        png_sha = None
        if png_path.is_file():
            png_sha = sha256_bytes(png_path.read_bytes())
        else:
            warnings.append("frame %s: PNG file missing next to sidecar" % frame_name)

        canonical_sha = canonical_sidecar_sha256(doc)
        fnv = doc.get("fnv1a64")
        row = {
            "frame": frame_name,
            "scenario": base,
            "variant": variant,
            "fnv1a64": fnv,
            "draw_calls": doc.get("draw_calls"),
            "live_textures": doc.get("live_textures"),
            "png_sha256": png_sha,
            "sidecar_canonical_sha256": canonical_sha,
            "placeholders": stats.get("placeholders", 0),
            "unresolved": stats.get("unresolved", 0),
            "text_missing_glyphs": stats.get("text_missing_glyphs", 0),
            "text_replacement_glyphs": stats.get("text_replacement_glyphs", 0),
            "text_missing_boxes": stats.get("text_missing_boxes", 0),
            "glyph_quads": stats.get("glyph_quads", 0),
            "texture_quads": stats.get("texture_quads", 0),
            "solid_quads": stats.get("solid_quads", 0),
            "text_blocks": stats.get("text_blocks", 0),
            "video_brushes": stats.get("video_brushes", 0),
            "material_brushes": stats.get("material_brushes", 0),
            "sprite_brushes": stats.get("sprite_brushes", 0),
        }
        sidecars.append(row)
        png_manifest_lines.append("%s\t%s\n" % (frame_name, png_sha or "missing"))
        sidecar_manifest_lines.append("%s\t%s\n" % (frame_name, canonical_sha))

        missing_glyphs = stats.get("text_missing_glyphs", 0) or 0
        if missing_glyphs or stats.get("text_replacement_glyphs", 0) or stats.get(
            "text_missing_boxes", 0
        ):
            missing_glyph_frames.append(
                {
                    "frame": frame_name,
                    "scenario": base,
                    "variant": variant,
                    "fnv1a64": fnv,
                    "text_missing_glyphs": missing_glyphs,
                    "text_replacement_glyphs": stats.get("text_replacement_glyphs", 0),
                    "text_missing_boxes": stats.get("text_missing_boxes", 0),
                }
            )

        if variant == "default":
            scenario_rows[base] = {
                "scenario": base,
                "fnv1a64": fnv,
                "draw_calls": doc.get("draw_calls"),
                "live_textures": doc.get("live_textures"),
                "stack_screens": doc.get("stack_screens"),
                "stack_assets": doc.get("stack_assets"),
                "stats": stats,
                "video_brush_resources": sorted(video_res),
                "material_brush_resources": sorted(material_res),
                "sprite_brush_resources": sorted(sprite_res),
                "unresolved_resources": sorted(map(str, unresolved)),
            }

    missing_variants: List[Dict[str, Any]] = []
    triplets_complete = 0
    for scenario in sorted(variant_presence):
        missing = [v for v in VARIANTS if v not in variant_presence[scenario]]
        if missing:
            missing_variants.append({"scenario": scenario, "missing": missing})
        else:
            triplets_complete += 1
    if missing_variants:
        message = "%d scenario(s) missing clear variants: %s" % (
            len(missing_variants),
            ", ".join(
                "%s(%s)" % (m["scenario"], "+".join(m["missing"])) for m in missing_variants
            ),
        )
        if require_triplets:
            violations.append(message)
        else:
            warnings.append(message)

    if not scenario_rows and sidecar_paths:
        violations.append("no default-variant scenario rows collected")

    stats_totals_int = {
        key: int(value) if float(value).is_integer() else value
        for key, value in sorted(stats_totals.items())
    }
    missing_glyph_scenarios = sorted({m["scenario"] for m in missing_glyph_frames})
    png_manifest_sha = sha256_bytes("".join(sorted(png_manifest_lines)).encode("utf-8"))
    sidecar_manifest_sha = sha256_bytes("".join(sorted(sidecar_manifest_lines)).encode("utf-8"))

    return {
        "sidecar_count": len(sidecar_paths),
        "scenario_count": len(scenario_rows),
        "variants": {
            variant: sum(1 for r in sidecars if r["variant"] == variant) for variant in VARIANTS
        },
        "triplets_complete": triplets_complete,
        "missing_variants": missing_variants,
        "viewports": [list(v) for v in sorted(viewports)],
        "stats_totals": stats_totals_int,
        "zero_required_stats": {
            key: stats_totals_int.get(key, 0) for key in ZERO_REQUIRED_STATS
        },
        "missing_glyph_frames": missing_glyph_frames,
        "missing_glyph_scenarios": missing_glyph_scenarios,
        "unresolved_resources": _sorted_unique(unresolved_resources),
        "brush_resources": {k: _sorted_unique(v) for k, v in brush_resources.items()},
        "scenarios": [scenario_rows[k] for k in sorted(scenario_rows)],
        "sidecars": sidecars,
        "canonical_sidecar_manifest_sha256": sidecar_manifest_sha,
        "png_manifest_sha256": png_manifest_sha,
        "violations": violations,
        "warnings": warnings,
    }


def _rel(repo: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def audit_source(repo: Path) -> Dict[str, Any]:
    real_files: List[Path] = []
    for pattern in REAL_PATH_GLOBS:
        real_files.extend(sorted(repo.glob(pattern)))
    # de-duplicate while keeping a deterministic sorted order
    real_files = sorted({p.resolve() for p in real_files})

    legacy_refs: List[Dict[str, Any]] = []
    include_violations: List[Dict[str, Any]] = []
    placeholder_sites: List[Dict[str, Any]] = []
    placeholder_writes: List[Dict[str, Any]] = []
    placeholder_declarations: List[Dict[str, Any]] = []

    for path in real_files:
        rel = _rel(repo, path)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            legacy_refs.append({"file": rel, "line": 0, "pattern": "read_error", "text": str(exc)})
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for name, pattern in LEGACY_REFERENCE_PATTERNS:
                if pattern.search(line):
                    legacy_refs.append(
                        {"file": rel, "line": lineno, "pattern": name, "text": line.strip()[:200]}
                    )
            if FORBIDDEN_INCLUDE_PATTERN.search(line):
                include_violations.append(
                    {"file": rel, "line": lineno, "text": line.strip()[:200]}
                )
            # Only the real renderer sources are checked for placeholder
            # counter writes; the demo aggregator legitimately sums the
            # renderer's read-only counter into its own totals struct.
            if rel.startswith("src/ui/real/"):
                for match in PLACEHOLDER_WRITE_PATTERN.finditer(line):
                    site = {
                        "file": rel,
                        "line": lineno,
                        "operator": match.group(1),
                        "text": line.strip()[:200],
                    }
                    placeholder_sites.append(site)
                    if rel == "src/ui/real/real_screen_renderer.h" and PLACEHOLDER_DECL_PATTERN.search(
                        line
                    ):
                        placeholder_declarations.append(site)
                    else:
                        placeholder_writes.append(site)

    legacy_inventory: List[Dict[str, Any]] = []
    for rel in LEGACY_REFERENCE_SCAN:
        path = repo / rel
        present = path.is_file()
        count = 0
        if present:
            text = path.read_text(encoding="utf-8", errors="replace")
            count = len(LEGACY_TOKEN_PATTERN.findall(text))
        legacy_inventory.append({"file": rel, "present": present, "bitmap_fallback_refs": count})

    violations: List[str] = []
    if legacy_refs:
        violations.append(
            "real host UI path references legacy bitmap fallback symbols: %d site(s)"
            % len(legacy_refs)
        )
    if include_violations:
        violations.append(
            "real host UI path includes legacy font headers: %d site(s)" % len(include_violations)
        )
    if placeholder_writes:
        violations.append(
            "RealScreenRenderer placeholder_quads is written at %d site(s) (expected always 0)"
            % len(placeholder_writes)
        )
    if not placeholder_declarations:
        violations.append(
            "RealScreenRenderer::Stats::placeholder_quads = 0 declaration not found"
        )

    return {
        "real_path_files_scanned": [_rel(repo, p) for p in real_files],
        "legacy_fallback_references": legacy_refs,
        "legacy_include_violations": include_violations,
        "placeholder_quads_sites": placeholder_sites,
        "placeholder_quads_declarations": placeholder_declarations,
        "placeholder_quads_writes": placeholder_writes,
        "legacy_bitmap_font_files": legacy_inventory,
        "clean": not violations,
        "violations": violations,
    }


def build_evidence(
    frames_dir: Path,
    repo: Path,
    require_triplets: bool = False,
    forbid_missing_glyphs: bool = False,
) -> Dict[str, Any]:
    frames = audit_frames(frames_dir, require_triplets=require_triplets)
    source = audit_source(repo)

    violations = list(frames["violations"]) + list(source["violations"])
    warnings = list(frames["warnings"])
    if forbid_missing_glyphs and frames["missing_glyph_frames"]:
        violations.append(
            "%d frame(s) report text_missing_glyphs (forbidden by --forbid-missing-glyphs)"
            % len(frames["missing_glyph_frames"])
        )

    missing_glyph_count = len(frames["missing_glyph_frames"])
    if violations:
        status = "FAIL"
    elif missing_glyph_count:
        status = "PASS_WITH_MISSING_GLYPH_RESIDUAL"
    else:
        status = "PASS"

    verdict = {
        "status": status,
        "real_path_placeholder_free": source["clean"]
        and frames["zero_required_stats"]["placeholders"] == 0
        and frames["zero_required_stats"]["unresolved"] == 0,
        "sidecar_placeholders": frames["zero_required_stats"]["placeholders"],
        "sidecar_unresolved": frames["zero_required_stats"]["unresolved"],
        "missing_glyph_frame_count": missing_glyph_count,
        "missing_glyph_scenarios": frames["missing_glyph_scenarios"],
        "violations": violations,
        "warnings": warnings,
    }

    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "frames": frames,
        "source_audit": source,
        "verdict": verdict,
    }


def print_summary(evidence: Dict[str, Any]) -> None:
    frames = evidence["frames"]
    source = evidence["source_audit"]
    verdict = evidence["verdict"]
    stats = frames["stats_totals"]
    zero = frames["zero_required_stats"]
    print(
        "frames: %d sidecars, %d scenarios (%d triplets complete), %d violations, %d warnings"
        % (
            frames["sidecar_count"],
            frames["scenario_count"],
            frames["triplets_complete"],
            len(frames["violations"]),
            len(frames["warnings"]),
        )
    )
    print(
        "zero-required: placeholders=%d unresolved=%d upload_failures=%d "
        "glyph_page_failures=%d glyph_quads_skipped=%d unresolved_sprite_brushes=%d"
        % (
            zero["placeholders"],
            zero["unresolved"],
            zero["upload_failures"],
            zero["glyph_page_failures"],
            zero["glyph_quads_skipped"],
            zero["unresolved_sprite_brushes"],
        )
    )
    print(
        "font atlas residuals: text_missing_glyphs=%d text_replacement_glyphs=%d "
        "text_missing_boxes=%d in %d frame(s) (%s)"
        % (
            stats.get("text_missing_glyphs", 0),
            stats.get("text_replacement_glyphs", 0),
            stats.get("text_missing_boxes", 0),
            len(frames["missing_glyph_frames"]),
            ", ".join(frames["missing_glyph_scenarios"]) or "-",
        )
    )
    print(
        "brushes counted: video=%d material=%d sprite=%d (unresolved sprite=0 requirement above)"
        % (
            stats.get("video_brushes", 0),
            stats.get("material_brushes", 0),
            stats.get("sprite_brushes", 0),
        )
    )
    print(
        "source: %d real-path files scanned, legacy refs=%d, legacy includes=%d, "
        "placeholder_quads writes=%d, clean=%s"
        % (
            len(source["real_path_files_scanned"]),
            len(source["legacy_fallback_references"]),
            len(source["legacy_include_violations"]),
            len(source["placeholder_quads_writes"]),
            source["clean"],
        )
    )
    for violation in verdict["violations"]:
        print("  [violation]", violation)
    for warning in verdict["warnings"]:
        print("  [warning]", warning)
    print("verdict: %s" % verdict["status"])


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit p88 real host UI frames + renderer sources for "
        "placeholder blocks and legacy 5x7 bitmap fallback usage."
    )
    parser.add_argument(
        "--frames",
        required=True,
        help="directory with <scenario>.json/.png (+ _black/_white) demo frames",
    )
    parser.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parents[2]),
        help="repository root for the source audit (default: this checkout)",
    )
    parser.add_argument(
        "--evidence",
        default=None,
        help="optional evidence JSON output path (default: %s under --repo)" % DEFAULT_EVIDENCE,
    )
    parser.add_argument(
        "--require-triplets",
        action="store_true",
        help="treat missing default/black/white clear variants as violations",
    )
    parser.add_argument(
        "--forbid-missing-glyphs",
        action="store_true",
        help="treat non-zero text_missing_glyphs as a violation",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress the printed summary")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    frames_dir = Path(args.frames)
    repo = Path(args.repo)
    if not frames_dir.is_dir():
        print("frames directory does not exist: %s" % frames_dir, file=sys.stderr)
        return 2
    if not repo.is_dir():
        print("repo directory does not exist: %s" % repo, file=sys.stderr)
        return 2

    evidence = build_evidence(
        frames_dir,
        repo,
        require_triplets=args.require_triplets,
        forbid_missing_glyphs=args.forbid_missing_glyphs,
    )
    if not args.quiet:
        print_summary(evidence)
    if args.evidence:
        out = Path(args.evidence)
        write_json(out, evidence)
        if not args.quiet:
            print("wrote %s %d bytes" % (out.as_posix(), out.stat().st_size))
    return 1 if evidence["verdict"]["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
