#!/usr/bin/env python3
"""p18 helper (agent-17): independent font-atlas / text parity + replay verifier.

This tool is a read-only verifier for the wave-5 real-UI asset chain. It does
not import ``bake_font_atlas.py`` or any owner p18/p22 module: every check
recomputes the expected result from the committed source inputs and the
on-disk cache artifacts, then compares against documented golden hashes.

Subcommands (default ``all``):

  atlas     Verify the 47 R8 pages against the dg.font-atlas/1 manifest
            (page sha256, glyph/missing rect bounds, packing overlap, ink,
            fragment parity) and independently recompute all 15 languages x
            main/heading stack coverage plus the three single faces from the
            manifest / font_manifest / corpus inputs, diffing every field
            against ``font_atlas_coverage.json``.
  text      Independently rescan the 101 widget layout JSONs and the 15-language
            localization table: recompute the committed atlas corpus (digest,
            composite/single literal codepoints, size histograms, stats),
            verify every UI string key/translation and confirm every glyph
            used by actual localized UI text resolves in the real stacks.
  captures  Compare a freshly regenerated p22 capture evidence JSON against the
            committed golden evidence (all 29 frames, fnv1a64 / png / json
            sha256, stats, parity + quad/d04 summaries) and assert runtime
            invariants (zero placeholder/missing glyph/upload/lookup failures).
  replay    Check fresh pipeline outputs (texture extraction inventory, font
            inventory, baked atlas metrics, converted texture fragment, game
            bundle packs/manifest and ui texture index) against golden hashes.

All commands are deterministic: the evidence JSON contains no timestamps or
absolute workspace paths, so re-running on identical inputs is byte-stable.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "dgps4.ui.p18_agent17_font_text_parity/1"
TOOL = "tools/ui/p18_agent17_font_text_parity.py"
ASCII_MIN = 32
ASCII_MAX = 126
PRINTABLE_ASCII_COUNT = ASCII_MAX - ASCII_MIN + 1
ROLE_KEYS = ("main", "heading")

# Documented pipeline hashes (wave-5 real-UI asset chain). These were recorded
# independently by the p18 owner and helper agents on several RDP VMs; the
# replay command checks that this VM's fresh outputs reproduce them byte for
# byte (generated files, not git-normalized blobs).
GOLDEN: dict[str, Any] = {
    "texture_inventory": {
        "sha256": "27992b2a5d431bdc9f5511fd816b89619a650406902139d2a0b7ec300874047b",
        "bytes": 2391037,
        "summary": {
            "texture_assets": 1138,
            "extracted": 1128,
            "skipped": 10,
            "failed": 0,
            "output_files": 4264,
            "output_bytes": 379519616,
        },
    },
    "font_inventory": {
        "sha256": "df7f6d225f0a8952948135db3f73550f421ec6271389091d2e27fc82c760e123",
        "bytes": 860361,
        "summary": {
            "font_files_total": 48,
            "unique_font_payloads_by_font_data_sha256": 39,
            "fonttools_parse_ok": 48,
            "freetype_load_ok": 48,
            "freetype_render_ok": 48,
            "ufont_wrapper_valid": 32,
        },
        "font_files_by_source": {"pak_ufont": 32, "pak_ttf_or_otf": 15, "loose": 1},
    },
    "font_atlas_manifest": {
        "sha256": "85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f",
        "bytes": 4096679,
    },
    "font_atlas_fragment": {
        "sha256": "6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8",
        "bytes": 32509,
    },
    "font_atlas_coverage": {
        "sha256": "be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa",
        "bytes": 51827,
    },
    "texture_fragment": {
        "sha256": "13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80",
        "bytes": 843707,
        "entries": 1101,
    },
    "ui_texture_index": {
        "sha256": "4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694",
        "bytes": 56881,
        "entries": 91,
        "layout_textures": 93,
        "resolved": 93,
    },
    "font_atlas_corpus": {
        "sha256": "b434fd4be75bfebba8e46d2c9720a343b509f9d13294496e5b5494f62f84e28e",
        "bytes": 36375,
    },
    "bundle_manifest": {
        "sha256": "03cb6a215c08a47df98f547d5820bacd19cd52b04ca8860881c0e54181d7d12f",
        "bytes": 514361,
        "entries": 1152,
        "entry_bytes": 1104336215,
    },
    "bundle_sha256sums": {
        "sha256": "ee223b88fdadfbc023089856a4f13fc43c6de708a39887146cbed79c81fada79",
        "bytes": 503,
    },
    "bundle_packs": {
        "core": (6, 952163, "c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940"),
        "data": (30, 1766737, "6a6d13a9fbf4934e18cbffc708e5c75e81469160a4b9a8e407bf2ddd199adcd1"),
        "fonts": (15, 41789450, "fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e"),
        "ui": (118, 71370880, "a5f9b3d3cb2b19307faa98d26edc2dfb871e6abd04df523375f1525fd3ce7c4b"),
        "textures": (983, 988695040, "90916af91db816984b357bf1a75630cb16ebd208b1a147bc98e2c9a075306159"),
    },
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _add(
    checks: list[dict[str, Any]],
    cid: str,
    ok: bool,
    detail: str,
    data: dict[str, Any] | None = None,
) -> None:
    item: dict[str, Any] = {"id": cid, "ok": bool(ok), "detail": detail}
    if data is not None:
        item["data"] = data
    checks.append(item)


def _result(checks: list[dict[str, Any]], extra: dict[str, Any] | None = None) -> dict[str, Any]:
    passed = sum(1 for c in checks if c["ok"])
    out: dict[str, Any] = {
        "checks": checks,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": passed,
            "checks_failed": len(checks) - passed,
            "all_ok": passed == len(checks),
        },
    }
    if extra:
        out.update(extra)
    return out


def _round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def px_to_q4(size: float) -> int:
    return _round_half_up(float(size) * 4.0)


def literal_string_from_text(obj: Any) -> str:
    """Return the first non-empty FText string exactly like the layout export."""
    if not isinstance(obj, dict):
        return ""
    for key in ("localized_string", "source_string", "culture_invariant_string", "text"):
        value = obj.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def printable_cps(text: str) -> set[int]:
    return {ord(ch) for ch in text if ord(ch) >= ASCII_MIN and ord(ch) != 0x7F}


def single_role_faces(font_manifest: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for key in ("accent", "prompt", "emphasis"):
        rec = (font_manifest.get("roles") or {}).get(key)
        if not isinstance(rec, dict):
            continue
        face = rec.get("default_face")
        if face and face not in out:
            out.append(str(face))
    return sorted(out)


def classify_font_name(name: Any, font_manifest: dict[str, Any]) -> tuple[str, str | None]:
    """(category, single face id) for a layout FontObject name."""
    single_faces = set(single_role_faces(font_manifest))
    wrappers = font_manifest.get("wrappers") or {}
    if isinstance(name, str):
        if name in wrappers:
            fid = wrappers[name]
            if fid in single_faces:
                return "single", str(fid)
        if name == "Font_Main":
            return "composite_main", None
        if name == "Font_Heading":
            return "composite_heading", None
        if name.lower().startswith("font_"):
            return "composite_main", None
    return "composite_main", None


# ---------------------------------------------------------------------------
# Atlas validation
# ---------------------------------------------------------------------------


def validate_glyph_records(
    manifest: dict[str, Any],
) -> tuple[dict[str, Any], dict[int, list[tuple[int, int, int, int, str]]], dict[str, set[int]], list[str]]:
    """Validate every glyph/size record and collect rects for packing checks."""
    problems: list[str] = []
    page_count = int(manifest.get("page_count", 0))
    page_w = int(manifest.get("page_width", 0))
    page_h = int(manifest.get("page_height", 0))
    stats = {
        "baked_faces": 0,
        "size_records": 0,
        "glyph_records": 0,
        "nonempty_glyphs": 0,
        "empty_glyphs": 0,
        "kerning_pairs": 0,
        "missing_boxes": 0,
    }
    rects: dict[int, list[tuple[int, int, int, int, str]]] = collections.defaultdict(list)
    face_pages: dict[str, set[int]] = collections.defaultdict(set)

    def bad(msg: str) -> None:
        if len(problems) < 60:
            problems.append(msg)

    for fid in sorted((manifest.get("faces") or {}).keys()):
        frec = manifest["faces"][fid]
        stats["baked_faces"] += 1
        if "stem" not in frec or "source_sha256" not in frec:
            bad(f"{fid}: missing stem/source metadata")
        stats["kerning_pairs"] += len(frec.get("kerning") or [])
        for sk in sorted((frec.get("sizes") or {}).keys(), key=int):
            sq = int(sk)
            srec = frec["sizes"][sk]
            stats["size_records"] += 1
            line = srec.get("line")
            if not isinstance(line, list) or len(line) != 4:
                bad(f"{fid}@{sq}: line tuple must have 4 ints")
            else:
                asc, desc, gap, lh = (int(v) for v in line)
                if lh <= 0:
                    bad(f"{fid}@{sq}: non-positive line_height {lh}")
                if abs(lh - (asc - desc + gap)) > 2:
                    bad(f"{fid}@{sq}: line_height {lh} inconsistent with {asc}-{desc}+{gap}")
            glyphs = srec.get("glyphs")
            if not isinstance(glyphs, list):
                bad(f"{fid}@{sq}: glyphs not a list")
                continue
            prev_cp = -1
            for g in glyphs:
                stats["glyph_records"] += 1
                if not isinstance(g, list) or len(g) != 11:
                    bad(f"{fid}@{sq}: glyph tuple is not 11 ints")
                    continue
                cp, gid, page, x, y, w, h, adv, lsb, bx, by = (int(v) for v in g)
                if cp <= prev_cp:
                    bad(f"{fid}@{sq}: glyph codepoints not strictly sorted ({prev_cp} -> {cp})")
                prev_cp = cp
                if adv < 0 or w < 0 or h < 0:
                    bad(f"{fid}@{sq} cp={cp}: negative metric")
                if page == -1:
                    stats["empty_glyphs"] += 1
                    if w != 0 or h != 0:
                        bad(f"{fid}@{sq} cp={cp}: empty bitmap must have w=h=0")
                elif 0 <= page < page_count:
                    stats["nonempty_glyphs"] += 1
                    if w <= 0 or h <= 0:
                        bad(f"{fid}@{sq} cp={cp}: placed glyph with zero extent")
                    if x < 0 or y < 0 or x + w > page_w or y + h > page_h:
                        bad(f"{fid}@{sq} cp={cp}: rect outside page {page}")
                    else:
                        face_pages[fid].add(page)
                        rects[page].append((x, y, w, h, f"{fid}@{sq} cp={cp}"))
                else:
                    bad(f"{fid}@{sq} cp={cp}: bad page index {page}")
            m = srec.get("missing")
            if not isinstance(m, list) or len(m) != 9:
                bad(f"{fid}@{sq}: missing tuple must have 9 ints")
            else:
                mp, mx, my, mw, mh = (int(v) for v in m[:5])
                stats["missing_boxes"] += 1
                if mp < 0 or mp >= page_count or mw <= 0 or mh <= 0:
                    bad(f"{fid}@{sq}: missing box has invalid page/extent")
                elif mx < 0 or my < 0 or mx + mw > page_w or my + mh > page_h:
                    bad(f"{fid}@{sq}: missing box outside page")
                else:
                    face_pages[fid].add(mp)
                    rects[mp].append((mx, my, mw, mh, f"{fid}@{sq} missing"))
    return stats, dict(rects), dict(face_pages), problems


def check_packing_and_ink(
    manifest: dict[str, Any],
    rects: dict[int, list[tuple[int, int, int, int, str]]],
    page_bytes: list[bytes],
) -> tuple[dict[str, Any], list[str]]:
    """Check all glyph/missing rects are disjoint and every non-empty rect inks."""
    page_w = int(manifest["page_width"])
    page_h = int(manifest["page_height"])
    pixel_format = str(manifest["pixel_format"])
    bpp = 1 if pixel_format == "r8" else 4
    expected_len = page_w * page_h * bpp
    problems: list[str] = []
    if len(page_bytes) != int(manifest["page_count"]):
        problems.append("page count mismatch")
        return {"overlaps": 0, "zero_ink": 0, "rects": 0}, problems
    occ = [bytearray(page_w * page_h) for _ in page_bytes]
    overlaps = 0
    zero_ink = 0
    rect_count = 0
    for pi in sorted(rects.keys()):
        if pi < 0 or pi >= len(page_bytes):
            problems.append(f"rect references invalid page {pi}")
            continue
        data = page_bytes[pi]
        if len(data) != expected_len:
            problems.append(f"page {pi} byte length {len(data)} != {expected_len}")
            continue
        occp = occ[pi]
        for x, y, w, h, desc in rects[pi]:
            rect_count += 1
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > page_w or y + h > page_h:
                if len(problems) < 40:
                    problems.append(f"rect out of bounds: {desc}")
                continue
            overlapped = False
            inked = False
            for row in range(y, y + h):
                start = row * page_w + x
                end = start + w
                if any(occp[start:end]):
                    overlapped = True
                if not inked:
                    if pixel_format == "r8":
                        if any(data[start:end]):
                            inked = True
                    else:
                        # rgba8: coverage lives in alpha; any byte is fine for ink.
                        if any(data[start * 4 : end * 4]):
                            inked = True
                occp[start:end] = b"\x01" * w
            if overlapped:
                overlaps += 1
                if len(problems) < 40:
                    problems.append(f"overlapping rect: {desc}")
            if not inked:
                zero_ink += 1
                if len(problems) < 40:
                    problems.append(f"zero-ink rect: {desc}")
    used_pages = [i for i, page in enumerate(occ) if any(page)]
    return {
        "rects": rect_count,
        "overlaps": overlaps,
        "zero_ink": zero_ink,
        "used_pages": len(used_pages),
    }, problems


def recompute_coverage(
    manifest: dict[str, Any],
    font_manifest: dict[str, Any],
    corpus: dict[str, Any],
) -> dict[str, Any]:
    """Independent coverage recomputation from manifest glyph sets + inputs."""
    faces = manifest["faces"]
    glyph_sets: dict[tuple[str, int], set[int]] = {}
    face_pages: dict[str, set[int]] = {}
    for fid, frec in faces.items():
        pages: set[int] = set()
        for sk, srec in frec["sizes"].items():
            sq = int(sk)
            cps: set[int] = set()
            for g in srec["glyphs"]:
                cp = int(g[0])
                cps.add(cp)
                page = int(g[2])
                if page >= 0:
                    pages.add(page)
            glyph_sets[(fid, sq)] = cps
            m = srec["missing"]
            if len(m) == 9 and int(m[0]) >= 0:
                pages.add(int(m[0]))
        face_pages[fid] = pages

    tiers = {
        "main": [int(v) for v in manifest["tiers"]["main_q4"]],
        "heading": [int(v) for v in manifest["tiers"]["heading_q4"]],
    }
    bpp = 1 if manifest["pixel_format"] == "r8" else 4
    page_bytes = int(manifest["page_width"]) * int(manifest["page_height"]) * bpp
    ascii_cps = set(range(ASCII_MIN, ASCII_MAX + 1))
    composite_cps = {int(c) for c in corpus["ui"]["composite_codepoints"]}
    face_role_cps: dict[tuple[str, str], set[int]] = collections.defaultdict(set)
    languages: list[dict[str, Any]] = []
    total_required = 0
    total_resolved = 0
    unresolved: list[dict[str, Any]] = []

    def resolve_role(stack: list[str], role: str, cp: int) -> str | None:
        rtiers = tiers[role]
        for fid in stack:
            if fid not in faces:
                continue
            if role not in (faces[fid].get("roles") or []):
                continue
            if all(cp in glyph_sets.get((fid, sq), set()) for sq in rtiers):
                return fid
        return None

    for L in font_manifest.get("languages") or []:
        lid = str(L["id"])
        stack_key = str(L["stack_key"])
        loc = {int(c) for c in (corpus.get("languages") or {}).get(lid, [])}
        smoke = {int(c) for c in (corpus.get("smoke") or {}).get(lid, [])}
        required = loc | composite_cps | ascii_cps | smoke
        rec: dict[str, Any] = {
            "id": lid,
            "table_code": str(L.get("table_code", "")),
            "stack_key": stack_key,
            "codepoints": {
                "localization": len(loc),
                "ui_composite": len(composite_cps),
                "ascii": len(ascii_cps),
                "smoke": len(smoke),
                "required_unique": len(required),
            },
        }
        lang_faces: set[str] = set()
        for role in ROLE_KEYS:
            stack_entries = ((font_manifest.get("stacks") or {}).get(role) or {}).get(stack_key)
            stack = [str(e["face"]) for e in (stack_entries or [])]
            resolved_map: dict[int, str] = {}
            for cp in sorted(required):
                chosen = resolve_role(stack, role, cp)
                if chosen is None:
                    unresolved.append({"language": lid, "role": role, "codepoint": cp})
                else:
                    resolved_map[cp] = chosen
                    face_role_cps[(chosen, role)].add(cp)
            faces_used = sorted(set(resolved_map.values()))
            lang_faces.update(faces_used)
            pages = sorted(set().union(*(face_pages[f] for f in faces_used))) if faces_used else []
            rec[role] = {
                "ok": len(resolved_map) == len(required),
                "required": len(required),
                "resolved": len(resolved_map),
                "missing_from_stacks": sorted(cp for cp in required if cp not in resolved_map),
                "faces_used": faces_used,
                "atlas_pages": pages,
                "atlas_pages_composite": len(pages),
                "atlas_mib_composite": round(len(pages) * page_bytes / 1048576.0, 3),
            }
            total_required += len(required)
            total_resolved += len(resolved_map)
        languages.append(rec)

    # Single-face coverage (non-full cmap faces use literal + ASCII cmap;
    # full-cmap faces enumerate every baked glyph at every size).
    single_info = corpus["ui"]["single"]
    full_cmap = {str(f) for f in (single_info.get("full_cmap_faces") or [])}
    single_expected: dict[str, dict[str, Any]] = {}
    single_sizes = {str(k): [int(v) for v in vals] for k, vals in (single_info.get("sizes_q4") or {}).items()}
    for fid in sorted(set(single_sizes) | full_cmap):
        if fid not in faces:
            continue
        all_face_sizes = sorted(int(sk) for sk in faces[fid]["sizes"].keys())
        sizes = sorted(single_sizes.get(fid) or all_face_sizes)
        first_sq = sizes[0]
        if fid in full_cmap:
            cps = set(glyph_sets[(fid, first_sq)])
            for sq in sizes[1:]:
                cps &= glyph_sets[(fid, sq)]
        else:
            cps = set(int(c) for c in (single_info.get("codepoints") or {}).get(fid, []))
        resolved = {cp for cp in cps if all(cp in glyph_sets.get((fid, sq), set()) for sq in sizes)}
        face_role_cps[(fid, "single")].update(resolved)
        single_expected[fid] = {
            "full_cmap": fid in full_cmap,
            "required_codepoints": len(cps),
            "resolved_codepoints": len(resolved),
            "missing_from_cmap": sorted(cps - resolved),
            "sizes_q4": sizes,
            "baked_glyph_slots": len(resolved) * len(sizes),
            "expected_glyph_slots": len(cps) * len(sizes),
            "atlas_pages": sorted(face_pages[fid]),
            "atlas_pages_count": len(face_pages[fid]),
            "ok": cps == resolved,
            "replacement_codepoint": faces[fid].get("replacement_codepoint"),
        }

    single_faces_baked = sorted(
        fid for fid, frec in faces.items() if (single_expected.get(fid) or {}).get("ok")
    )
    single_pages = set().union(*(face_pages[f] for f in single_faces_baked)) if single_faces_baked else set()
    for rec in languages:
        composite_pages = set(rec["main"]["atlas_pages"]) | set(rec["heading"]["atlas_pages"])
        with_single = composite_pages | single_pages
        rec["working_set"] = {
            "composite_pages": len(composite_pages),
            "composite_mib": round(len(composite_pages) * page_bytes / 1048576.0, 3),
            "with_single_faces_pages": len(with_single),
            "with_single_faces_mib": round(len(with_single) * page_bytes / 1048576.0, 3),
        }

    face_roles_expected: dict[tuple[str, str], dict[str, Any]] = {}
    for (fid, role), cps in face_role_cps.items():
        if role == "single":
            face_sizes = sorted(
                single_sizes.get(fid) or [int(sk) for sk in faces[fid]["sizes"].keys()]
            )
        else:
            face_sizes = tiers[role]
        ok = all(
            cp in glyph_sets.get((fid, sq), set())
            for cp in cps
            for sq in face_sizes
        )
        face_roles_expected[(fid, role)] = {
            "required_codepoints": len(cps),
            "sizes_q4": face_sizes,
            "all_glyphs_baked_at_all_sizes": ok,
        }

    return {
        "languages": languages,
        "required_resolutions": total_required,
        "resolved": total_resolved,
        "unresolved": unresolved,
        "face_role_cps": {f"{k[0]}|{k[1]}": sorted(v) for k, v in face_role_cps.items()},
        "face_roles_expected": face_roles_expected,
        "face_pages": face_pages,
        "single_expected": single_expected,
        "single_faces_baked": single_faces_baked,
        "glyph_sets": glyph_sets,
        "tiers": tiers,
        "page_bytes": page_bytes,
    }


def _compare_expected(got: Any, expected: Any, path: str, mismatches: list[str], limit: int = 60) -> None:
    """Recursive comparison appending readable mismatch paths."""
    if len(mismatches) >= limit:
        return
    if isinstance(expected, dict):
        if not isinstance(got, dict):
            mismatches.append(f"{path}: expected object, got {type(got).__name__}")
            return
        for key in sorted(set(expected) | set(got)):
            _compare_expected(got.get(key), expected.get(key), f"{path}.{key}", mismatches, limit)
        return
    if isinstance(expected, list):
        if not isinstance(got, list):
            mismatches.append(f"{path}: expected list, got {type(got).__name__}")
            return
        if got != expected:
            mismatches.append(f"{path}: list differs (got {len(got)} items, expected {len(expected)})")
        return
    if isinstance(expected, float):
        if not isinstance(got, (int, float)) or abs(float(got) - expected) > 1e-6:
            mismatches.append(f"{path}: got {got!r}, expected {expected!r}")
        return
    if got != expected:
        mismatches.append(f"{path}: got {got!r}, expected {expected!r}")


def _diff_keys(mismatches: list[str], prefix: str, got: Any, expected: dict[str, Any], limit: int = 80) -> None:
    if len(mismatches) >= limit or not isinstance(got, dict):
        if not isinstance(got, dict):
            mismatches.append(f"{prefix}: not an object")
        return
    for key, want in expected.items():
        if got.get(key) != want:
            mismatches.append(f"{prefix}.{key}: got {got.get(key)!r}, expected {want!r}")


def cmd_atlas(repo: Path, atlas_dir: Path, pages_dir: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    artifacts: dict[str, Any] = {}
    manifest_path = atlas_dir / "font_atlas_manifest.json"
    fragment_path = atlas_dir / "font_atlas_fragment.json"
    coverage_path = atlas_dir / "font_atlas_coverage.json"
    corpus_path = atlas_dir / "font_atlas_corpus.json"
    font_manifest_path = repo / "data" / "ui" / "font_manifest.json"
    missing = [
        str(p)
        for p in (manifest_path, fragment_path, coverage_path, corpus_path, font_manifest_path)
        if not p.is_file()
    ]
    if missing:
        _add(checks, "atlas.inputs_present", False, "missing inputs: " + ", ".join(missing))
        return _result(checks, {"artifacts": artifacts})

    manifest_bytes = manifest_path.read_bytes()
    fragment_bytes = fragment_path.read_bytes()
    coverage_bytes = coverage_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    fragment = json.loads(fragment_bytes.decode("utf-8"))
    coverage = json.loads(coverage_bytes.decode("utf-8"))
    corpus = load_json(corpus_path)
    font_manifest = load_json(font_manifest_path)
    artifacts["font_atlas_manifest"] = {
        "sha256": sha256_bytes(manifest_bytes),
        "bytes": len(manifest_bytes),
        "pages": manifest.get("page_count"),
        "glyph_records": (manifest.get("summary") or {}).get("glyph_records"),
    }
    artifacts["font_atlas_fragment"] = {"sha256": sha256_bytes(fragment_bytes), "bytes": len(fragment_bytes)}
    artifacts["font_atlas_coverage"] = {"sha256": sha256_bytes(coverage_bytes), "bytes": len(coverage_bytes)}
    artifacts["font_atlas_corpus"] = {"sha256": sha256_file(corpus_path), "bytes": corpus_path.stat().st_size}
    artifacts["font_manifest"] = {"sha256": sha256_file(font_manifest_path), "bytes": font_manifest_path.stat().st_size}

    _add(
        checks,
        "atlas.manifest_schema",
        manifest.get("schema") == "dg.font-atlas/1"
        and manifest.get("pixel_format") == "r8"
        and int(manifest.get("page_width", 0)) == 1024
        and int(manifest.get("page_height", 0)) == 1024
        and int(manifest.get("page_count", 0)) == 47
        and len(manifest.get("pages") or []) == 47,
        f"schema={manifest.get('schema')} pages={manifest.get('page_count')} size="
        f"{manifest.get('page_width')}x{manifest.get('page_height')} fmt={manifest.get('pixel_format')}",
    )

    # --- Page files -------------------------------------------------------
    pages = manifest.get("pages") or []
    page_bytes_list: list[bytes] = []
    page_problems: list[str] = []
    seen_hash: set[str] = set()
    nonzero_pages = 0
    total_page_bytes = 0
    for i, page in enumerate(pages):
        name = f"font_atlas_{i:03d}.r8"
        path = pages_dir / name
        expected_bytes = 1024 * 1024
        if not path.is_file():
            page_problems.append(f"missing page file {name}")
            page_bytes_list.append(b"")
            continue
        data = path.read_bytes()
        page_bytes_list.append(data)
        total_page_bytes += len(data)
        if int(page.get("index", -1)) != i:
            page_problems.append(f"{name}: index {page.get('index')} != {i}")
        if page.get("file") != name:
            page_problems.append(f"{name}: manifest file field {page.get('file')!r}")
        if len(data) != expected_bytes or int(page.get("bytes", -1)) != expected_bytes:
            page_problems.append(f"{name}: byte length {len(data)} != {expected_bytes}")
        digest = sha256_bytes(data)
        if digest != page.get("sha256"):
            page_problems.append(f"{name}: sha256 mismatch")
        if digest in seen_hash:
            page_problems.append(f"{name}: duplicate page content")
        seen_hash.add(digest)
        if any(data):
            nonzero_pages += 1
        else:
            page_problems.append(f"{name}: all-zero page")
        if page.get("width") != 1024 or page.get("height") != 1024:
            page_problems.append(f"{name}: non-1024 dimensions")
        if page.get("pixel_format") != "r8" or page.get("srgb") is not False or page.get("mip_count") != 1:
            page_problems.append(f"{name}: format/srgb/mip metadata mismatch")
        if page.get("path") != f"textures/ui/font_atlas/font_atlas_{i:03d}":
            page_problems.append(f"{name}: bundle path {page.get('path')!r}")
    total_bytes_manifest = int(manifest.get("total_page_bytes", -1))
    _add(
        checks,
        "atlas.page_files",
        not page_problems and len(pages) == 47 and total_page_bytes == total_bytes_manifest == 49283072,
        f"{len(pages)} pages, {total_page_bytes} B, unique_sha={len(seen_hash)}, nonzero={nonzero_pages}, "
        f"problems={len(page_problems)}",
        {"problems": page_problems[:10]},
    )

    # --- Glyph / missing / line records ----------------------------------
    stats, rects, face_pages, rec_problems = validate_glyph_records(manifest)
    face_sizes: dict[str, list[int]] = {
        fid: sorted(int(sk) for sk in frec["sizes"].keys())
        for fid, frec in (manifest.get("faces") or {}).items()
    }
    expected_stats = {
        "baked_faces": 15,
        "size_records": 145,
        "glyph_records": 92157,
        "nonempty_glyphs": 92011,
        "empty_glyphs": 146,
        "kerning_pairs": 11595,
        "missing_boxes": 145,
    }
    _add(
        checks,
        "atlas.glyph_record_schema",
        not rec_problems and stats == expected_stats,
        f"faces={stats['baked_faces']} sizes={stats['size_records']} glyphs={stats['glyph_records']} "
        f"nonempty={stats['nonempty_glyphs']} empty={stats['empty_glyphs']} kern={stats['kerning_pairs']} "
        f"problems={len(rec_problems)}",
        {"stats": stats, "expected": expected_stats, "problems": rec_problems[:10]},
    )
    summary = manifest.get("summary") or {}
    cov_summary = coverage.get("summary") or {}
    count_pairs = {
        "baked_faces": (summary.get("faces_baked"), cov_summary.get("faces_baked"), 15),
        "size_records": (summary.get("size_records"), cov_summary.get("size_records"), 145),
        "glyph_records": (summary.get("glyph_records"), cov_summary.get("glyph_records"), 92157),
        "nonempty_glyphs": (summary.get("nonempty_glyphs"), cov_summary.get("nonempty_glyphs"), 92011),
        "kerning_pairs": (summary.get("kerning_pairs"), cov_summary.get("kerning_pairs"), 11595),
    }
    count_problems = [
        f"{k}: manifest={v[0]} coverage={v[1]} expected={v[2]}"
        for k, v in count_pairs.items()
        if not (v[0] == v[1] == v[2])
    ]
    if summary.get("pages") != 47 or cov_summary.get("pages") != 47:
        count_problems.append("pages count mismatch")
    if summary.get("faces_selected") != 17 or summary.get("faces_unbaked") != 2:
        count_problems.append("faces_selected/faces_unbaked mismatch")
    if float(summary.get("atlas_mib", -1)) != 47.0 or cov_summary.get("page_bytes") != 49283072:
        count_problems.append("atlas_mib/page_bytes mismatch")
    _add(
        checks,
        "atlas.summary_counts",
        not count_problems,
        f"faces_baked={stats['baked_faces']} sizes={stats['size_records']} glyphs={stats['glyph_records']} "
        f"nonempty={stats['nonempty_glyphs']} kern={stats['kerning_pairs']} pages=47",
        {"problems": count_problems},
    )

    # --- Packing overlap + ink -------------------------------------------
    pack_stats, pack_problems = check_packing_and_ink(manifest, rects, page_bytes_list)
    _add(
        checks,
        "atlas.packing_and_ink",
        not pack_problems
        and pack_stats["overlaps"] == 0
        and pack_stats["zero_ink"] == 0
        and pack_stats["rects"] == stats["nonempty_glyphs"] + stats["missing_boxes"]
        and pack_stats["used_pages"] == 47,
        f"rects={pack_stats['rects']} overlaps={pack_stats['overlaps']} zero_ink={pack_stats['zero_ink']} "
        f"used_pages={pack_stats['used_pages']}/47",
        {"problems": pack_problems[:10]},
    )

    # --- Fragment parity --------------------------------------------------
    frag_problems: list[str] = []
    entries = fragment.get("entries") or []
    page_entries = [e for e in entries if str(e.get("path", "")).startswith("textures/ui/font_atlas/")]
    data_entries = [e for e in entries if e.get("path") == "data/ui/font_atlas"]
    if fragment.get("schema") != "dg.asset-fragment/1":
        frag_problems.append(f"fragment schema {fragment.get('schema')!r}")
    if len(page_entries) != 47 or len(data_entries) != 1 or len(entries) != 48:
        frag_problems.append(f"fragment entries pages={len(page_entries)} data={len(data_entries)} total={len(entries)}")
    by_path = {e.get("path"): e for e in page_entries}
    for i, page in enumerate(pages):
        entry = by_path.get(page.get("path"))
        if not entry:
            frag_problems.append(f"missing fragment page entry {page.get('path')}")
            continue
        meta = entry.get("meta") or {}
        if (
            entry.get("sha256") != page.get("sha256")
            or int(entry.get("raw_size", -1)) != int(page.get("bytes", -2)) != 1048576
            or entry.get("format") != "r8"
            or meta.get("width") != 1024
            or meta.get("height") != 1024
            or meta.get("pixel_format") != "r8"
            or meta.get("mip_count") != 1
            or meta.get("srgb") is not False
        ):
            frag_problems.append(f"fragment page entry mismatch {page.get('path')}")
    if data_entries:
        de = data_entries[0]
        meta = de.get("meta") or {}
        if (
            de.get("sha256") != artifacts["font_atlas_manifest"]["sha256"]
            or int(de.get("raw_size", -1)) != len(manifest_bytes)
            or de.get("format") != "json"
            or meta.get("schema") != "dg.font-atlas/1"
        ):
            frag_problems.append("fragment data entry does not match manifest bytes")
    if fragment.get("producer") != "x13-bake-font-atlas/1.0":
        frag_problems.append(f"unexpected fragment producer {fragment.get('producer')!r}")
    _add(
        checks,
        "atlas.fragment_parity",
        not frag_problems,
        f"entries={len(entries)} (pages={len(page_entries)}, data={len(data_entries)}), "
        f"source_root_set={bool(fragment.get('source_root'))}, problems={len(frag_problems)}",
        {"problems": frag_problems[:10]},
    )

    # --- Independent coverage recomputation ------------------------------
    recomp = recompute_coverage(manifest, font_manifest, corpus)
    cov_problems: list[str] = []

    cover_langs = coverage.get("languages") or []
    if len(cover_langs) != len(recomp["languages"]):
        cov_problems.append(f"languages count {len(cover_langs)} != {len(recomp['languages'])}")
    for got_lang, want_lang in zip(cover_langs, recomp["languages"]):
        _compare_expected(got_lang, want_lang, f"languages[{want_lang['id']}]", cov_problems)
    if len(cov_problems) < 60:
        cov_problems.append("__lang_done__")

    # Face records.
    for fid in sorted(manifest["faces"].keys()):
        frec = manifest["faces"][fid]
        got = (coverage.get("faces") or {}).get(fid)
        if not isinstance(got, dict):
            cov_problems.append(f"faces.{fid}: missing in coverage")
            continue
        gsizes = face_sizes[fid]
        glyph_count = sum(len(frec["sizes"][str(sq)]["glyphs"]) for sq in gsizes)
        nonempty = sum(
            1 for sq in gsizes for g in frec["sizes"][str(sq)]["glyphs"] if int(g[2]) >= 0
        )
        expected_face = {
            "stem": frec.get("stem"),
            "source_sha256": frec.get("source_sha256"),
            "source_bytes": frec.get("source_bytes"),
            "baked_sizes_q4": gsizes,
            "size_records": len(gsizes),
            "glyph_records": glyph_count,
            "nonempty_glyphs": nonempty,
            "replacement_codepoint": frec.get("replacement_codepoint"),
            "kerning_pairs": len(frec.get("kerning") or []),
            "atlas_pages": sorted(face_pages.get(fid, set())),
            "missing_box_all_sizes": all(
                len(frec["sizes"][str(sq)].get("missing") or []) == 9
                and int(frec["sizes"][str(sq)]["missing"][3]) > 0
                and int(frec["sizes"][str(sq)]["missing"][4]) > 0
                for sq in gsizes
            ),
        }
        for key, want in expected_face.items():
            if got.get(key) != want:
                cov_problems.append(f"faces.{fid}.{key}: got {got.get(key)!r}, expected {want!r}")
        roles_got = got.get("roles") or {}
        roles_expected: dict[str, Any] = {}
        for role in sorted(frec.get("roles") or []):
            exp = recomp["face_roles_expected"].get((fid, role))
            if exp is not None:
                roles_expected[role] = exp
        if roles_got != roles_expected:
            cov_problems.append(f"faces.{fid}.roles differs")
    # Single faces.
    single_got = coverage.get("single_faces") or {}
    if single_got != recomp["single_expected"]:
        for fid in sorted(set(single_got) | set(recomp["single_expected"])):
            gv = single_got.get(fid)
            ev = recomp["single_expected"].get(fid)
            if gv != ev:
                cov_problems.append(f"single_faces.{fid}: coverage mismatch")
    # Unbaked faces.
    unbaked_exp = {
        fid: {"required_codepoints": 0, "reason": reason, "in_font_manifest": fid in (font_manifest.get("faces") or {})}
        for fid, reason in sorted((manifest.get("unbaked_faces") or {}).items())
    }
    if coverage.get("unbaked_faces") != unbaked_exp:
        cov_problems.append("unbaked_faces mismatch")
    # Checks + summary.
    exp_checks = {
        "all_faces_have_missing_box_at_all_sizes": True,
        "all_languages_covered": True,
        "all_pages_hashed": True,
        "all_role_glyphs_baked_at_all_role_sizes": True,
        "all_selected_faces_accounted": True,
        "all_single_faces_ok": True,
        "coverage_zero_unexplained_misses": True,
        "manifest_fragment_page_count_consistent": True,
    }
    if coverage.get("checks") != exp_checks:
        cov_problems.append("coverage.checks mismatch")
    summary_expected = {
        "all_ok": True,
        "atlas_mib": 47.0,
        "baked_glyph_misses": 0,
        "faces_baked": 15,
        "faces_selected": 17,
        "faces_unbaked": 2,
        "fragment_bytes": len(fragment_bytes),
        "glyph_records": 92157,
        "kerning_pairs": 11595,
        "languages": 15,
        "manifest_bytes": len(manifest_bytes),
        "nonempty_glyphs": 92011,
        "padding": 1,
        "page_bytes": 49283072,
        "page_size": [1024, 1024],
        "pages": 47,
        "pixel_format": "r8",
        "required_resolutions": recomp["required_resolutions"],
        "resolved": recomp["resolved"],
        "roles_checked": 30,
        "single_baked_misses": 0,
        "size_records": 145,
        "unexplained_misses": 0,
        "unresolved_from_stacks": 0,
    }
    for key, want in summary_expected.items():
        if cov_summary.get(key) != want:
            cov_problems.append(f"summary.{key}: got {cov_summary.get(key)!r}, expected {want!r}")
    for key in ("unresolved", "baked_glyph_misses", "single_baked_misses"):
        if coverage.get(key) != []:
            cov_problems.append(f"coverage.{key} is not empty")
    cov_problems = [p for p in cov_problems if p != "__lang_done__"]
    if cov_problems and len(cov_problems) > 20:
        cov_problems = cov_problems[:20] + [f"... {len(cov_problems) - 20} more"]
    role_totals = {
        f"{lang['id']}/{role}": f"{lang[role]['resolved']}/{lang[role]['required']}"
        for lang in recomp["languages"]
        for role in ROLE_KEYS
    }
    _add(
        checks,
        "atlas.coverage_recompute",
        not cov_problems
        and recomp["required_resolutions"] == 16064
        and recomp["resolved"] == 16064
        and not recomp["unresolved"],
        f"{len(recomp['languages'])} languages x 2 roles: resolved {recomp['resolved']}/"
        f"{recomp['required_resolutions']}, single faces={len(recomp['single_expected'])}, "
        f"mismatches vs coverage.json={len(cov_problems)}",
        {
            "role_resolution": role_totals,
            "single_faces": {
                fid: f"{v['resolved_codepoints']}/{v['required_codepoints']}"
                for fid, v in recomp["single_expected"].items()
            },
            "mismatches": cov_problems[:20],
        },
    )

    # --- Replacement policy ----------------------------------------------
    repl_problems: list[str] = []
    for fid, frec in manifest["faces"].items():
        repl = frec.get("replacement_codepoint")
        if (manifest.get("replacement_codepoints") or {}).get(fid) != repl:
            repl_problems.append(f"{fid}: manifest replacement mismatch")
        if (coverage.get("faces") or {}).get(fid, {}).get("replacement_codepoint") != repl:
            repl_problems.append(f"{fid}: coverage replacement mismatch")
        gsets = [recomp["glyph_sets"][(fid, sq)] for sq in face_sizes[fid]]
        if repl is not None and not all(repl in gs for gs in gsets):
            repl_problems.append(f"{fid}: replacement cp {repl} not baked at every size")
        missing_ok = all(
            len(manifest["faces"][fid]["sizes"][str(sq)]["missing"]) == 9
            and int(manifest["faces"][fid]["sizes"][str(sq)]["missing"][3]) > 0
            for sq in face_sizes[fid]
        )
        if not missing_ok:
            repl_problems.append(f"{fid}: missing .notdef box absent at a size")
    _add(
        checks,
        "atlas.replacement_policy",
        not repl_problems,
        f"replacement_codepoints={len(manifest.get('replacement_codepoints') or {})}, problems={len(repl_problems)}",
        {"problems": repl_problems[:10]},
    )

    return _result(checks, {"artifacts": artifacts})


# ---------------------------------------------------------------------------
# Text / layout / localization parity
# ---------------------------------------------------------------------------


def _layout_paths(layouts_dir: Path) -> list[Path]:
    return [
        p
        for p in layouts_dir.rglob("*.json")
        if p.name not in ("index.json", "screens.json")
    ]


def recompute_ui_literals(
    layout_docs: list[tuple[str, dict[str, Any]]],
    font_manifest: dict[str, Any],
) -> dict[str, Any]:
    """Recompute the committed atlas corpus UI literals independently.

    ``layout_docs`` is ``[(relative_posix_path, parsed_doc), ...]``.
    Returns the expected corpus fields plus the list of text objects used for
    glyph resolution checks.
    """
    single_faces = single_role_faces(font_manifest)
    single_set = set(single_faces)
    wrappers = font_manifest.get("wrappers") or {}
    single_literal: dict[str, set[int]] = {fid: set() for fid in single_faces}
    single_sizes: dict[str, set[int]] = {fid: set() for fid in single_faces}
    hist_main: collections.Counter[int] = collections.Counter()
    hist_heading: collections.Counter[int] = collections.Counter()
    hist_single: dict[str, collections.Counter[int]] = {fid: collections.Counter() for fid in single_faces}
    none_rows: collections.Counter[str] = collections.Counter()
    composite: set[int] = set()
    stats = {
        "layout_files": len(layout_docs),
        "widgets": 0,
        "widgets_with_literal": 0,
        "texts_rows": 0,
        "texts_rows_with_literal": 0,
        "texts_rows_unmapped_literal": 0,
        "nested_ftext_literals": 0,
    }
    font_names: collections.Counter[str] = collections.Counter()

    def record_literal(
        cps: set[int],
        font_obj: dict[str, Any],
        *,
        count_size: bool,
    ) -> tuple[str, str | None]:
        name = (font_obj.get("FontObject") or {}).get("name") if isinstance(font_obj, dict) else None
        if isinstance(name, str):
            font_names[name] += 1
        category, sfid = classify_font_name(name, font_manifest)
        if category == "single" and sfid is not None and sfid in single_set:
            single_literal[sfid].update(cps)
            label = f"single:{sfid}"
        else:
            composite.update(cps)
            label = category
        size = font_obj.get("Size") if isinstance(font_obj, dict) else None
        if count_size:
            if size is None:
                none_rows[label] += 1
            else:
                q4 = px_to_q4(float(size))
                if category == "single" and sfid is not None and sfid in single_set:
                    single_sizes[sfid].add(q4)
                    hist_single[sfid][q4] += 1
                elif category == "composite_heading":
                    hist_heading[q4] += 1
                else:
                    hist_main[q4] += 1
        return category, sfid

    for _rel, doc in layout_docs:
        widgets = doc.get("widgets") or []
        stats["widgets"] += len(widgets)
        wmap: dict[str, dict[str, Any]] = {}
        for w in widgets:
            if isinstance(w, dict) and isinstance(w.get("path"), str):
                wmap[w["path"]] = w
        for w in widgets:
            if not isinstance(w, dict):
                continue
            text = literal_string_from_text(w.get("text"))
            if not text:
                continue
            cps = printable_cps(text)
            if not cps:
                continue
            stats["widgets_with_literal"] += 1
            font_obj = w.get("font") if isinstance(w.get("font"), dict) else {}
            record_literal(cps, font_obj, count_size=True)
        for row in doc.get("texts") or []:
            if not isinstance(row, dict):
                continue
            stats["texts_rows"] += 1
            text = literal_string_from_text(row)
            if not text:
                continue
            cps = printable_cps(text)
            if not cps:
                continue
            stats["texts_rows_with_literal"] += 1
            loc = str(row.get("location", ""))
            wp = loc[len("widget:") :] if loc.startswith("widget:") else None
            if wp and wp.endswith(".Text"):
                wp = wp[:-5]
            widget = wmap.get(wp) if wp else None
            if widget is None:
                stats["texts_rows_unmapped_literal"] += 1
                composite.update(cps)
                continue
            font_obj = widget.get("font") if isinstance(widget.get("font"), dict) else {}
            record_literal(cps, font_obj, count_size=False)

        def walk(obj: Any) -> None:
            if isinstance(obj, dict):
                if "history_type" in obj and any(
                    k in obj
                    for k in ("source_string", "localized_string", "culture_invariant_string", "text")
                ):
                    text = literal_string_from_text(obj)
                    if text:
                        cps = printable_cps(text)
                        if cps:
                            stats["nested_ftext_literals"] += 1
                            composite.update(cps)
                    return
                for value in obj.values():
                    walk(value)
            elif isinstance(obj, list):
                for value in obj:
                    walk(value)

        for w in widgets:
            if isinstance(w, dict):
                walk({k: v for k, v in w.items() if k != "text"})
        wb = doc.get("widget_blueprint")
        walk(wb.get("defaults") if isinstance(wb, dict) else None)
        walk(doc.get("animations"))

    # A full-cmap single face is the role wrapper for the "prompt" role.
    prompt_rec = (font_manifest.get("roles") or {}).get("prompt") or {}
    prompt_face = prompt_rec.get("default_face") if isinstance(prompt_rec, dict) else None
    full_cmap = [str(prompt_face)] if prompt_face in single_set else []
    single_required: dict[str, list[int]] = {}
    for fid in single_faces:
        if fid in full_cmap:
            continue
        single_required[fid] = sorted(single_literal[fid] | set(range(ASCII_MIN, ASCII_MAX + 1)))

    return {
        "composite_codepoints": sorted(composite),
        "single": {
            "full_cmap_faces": full_cmap,
            "literal_codepoints": {fid: sorted(v) for fid, v in single_literal.items()},
            "codepoints": single_required,
            "sizes_q4": {fid: sorted(v) for fid, v in single_sizes.items()},
        },
        "size_histogram_q4": {
            "composite_main": {str(k): v for k, v in sorted(hist_main.items())},
            "composite_heading": {str(k): v for k, v in sorted(hist_heading.items())},
            "single": {fid: {str(k): v for k, v in sorted(hist_single[fid].items())} for fid in single_faces},
        },
        "size_none_rows": dict(sorted(none_rows.items())),
        "stats": stats,
        "font_names": dict(sorted(font_names.items())),
    }


def load_layout_docs(layouts_dir: Path) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, Any]]:
    paths = _layout_paths(layouts_dir)
    ordered = sorted(paths, key=lambda p: p.relative_to(layouts_dir).as_posix().casefold())
    docs: list[tuple[str, dict[str, Any]]] = []
    digest_lines: list[str] = []
    for path in ordered:
        raw = path.read_bytes()
        rel = path.relative_to(layouts_dir).as_posix()
        digest_lines.append(f"{rel}:{sha256_bytes(raw)}\n")
        docs.append((rel, json.loads(raw.decode("utf-8"))))
    digest = sha256_bytes("".join(digest_lines).encode("utf-8"))
    return docs, {"layout_files": len(docs), "digest_sha256": digest}


def cmd_text(repo: Path, atlas_dir: Path, pages_dir: Path) -> dict[str, Any]:
    del pages_dir  # text parity only needs manifest metrics, not page pixels
    checks: list[dict[str, Any]] = []
    layouts_dir = repo / "analysis" / "ui" / "layouts"
    loc_path = repo / "analysis" / "text" / "extracted" / "localization_long.json"
    loc_map_path = repo / "analysis" / "text" / "localization_map.json"
    font_manifest_path = repo / "data" / "ui" / "font_manifest.json"
    corpus_path = atlas_dir / "font_atlas_corpus.json"
    manifest_path = atlas_dir / "font_atlas_manifest.json"
    required = (layouts_dir, loc_path, loc_map_path, font_manifest_path, corpus_path, manifest_path)
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        _add(checks, "text.inputs_present", False, "missing inputs: " + ", ".join(missing))
        return _result(checks)

    font_manifest = load_json(font_manifest_path)
    corpus = load_json(corpus_path)
    manifest = load_json(manifest_path)
    loc = load_json(loc_path)
    loc_map = load_json(loc_map_path)
    layout_docs, layout_digest = load_layout_docs(layouts_dir)

    # --- Layout literal recomputation vs committed corpus ----------------
    recomputed = recompute_ui_literals(layout_docs, font_manifest)
    corpus_problems: list[str] = []
    ui = corpus.get("ui") or {}
    _diff_keys(
        corpus_problems,
        "corpus.ui",
        {**ui, "stats": None},  # stats compared separately below
        {"composite_codepoints": recomputed["composite_codepoints"]},
        limit=20,
    )
    if sorted(int(c) for c in ui.get("composite_codepoints") or []) != recomputed["composite_codepoints"]:
        corpus_problems.append("composite_codepoints differ")
    single_corpus = ui.get("single") or {}
    for key in ("full_cmap_faces", "literal_codepoints", "codepoints", "sizes_q4"):
        if single_corpus.get(key) != recomputed["single"][key]:
            corpus_problems.append(f"single.{key} differs")
    hist = ui.get("size_histogram_q4") or {}
    for key in ("composite_main", "composite_heading"):
        if hist.get(key) != recomputed["size_histogram_q4"][key]:
            corpus_problems.append(f"size_histogram_q4.{key} differs")
    if (hist.get("single") or {}) != recomputed["size_histogram_q4"]["single"]:
        corpus_problems.append("size_histogram_q4.single differs")
    if ui.get("size_none_rows") != recomputed["size_none_rows"]:
        corpus_problems.append(
            f"size_none_rows got {recomputed['size_none_rows']} expected {ui.get('size_none_rows')}"
        )
    stats_expected = {
        **recomputed["stats"],
        "composite_codepoints": len(recomputed["composite_codepoints"]),
        "single_literal_codepoints": {
            fid: len(v) for fid, v in recomputed["single"]["literal_codepoints"].items()
        },
    }
    stats_got = ui.get("stats") or {}
    for key, want in stats_expected.items():
        if stats_got.get(key) != want:
            corpus_problems.append(f"stats.{key}: got {stats_got.get(key)!r}, expected {want!r}")
    # Localization raw table stats in the corpus stats block.
    unique_keys = sorted({str(r["key"]) for r in loc.get("records") or []})
    tables_count = len(loc_map.get("tables") or [])
    if stats_got.get("raw_entries") != len(unique_keys):
        corpus_problems.append(f"stats.raw_entries {stats_got.get('raw_entries')} != {len(unique_keys)}")
    if stats_got.get("raw_tables") != tables_count:
        corpus_problems.append(f"stats.raw_tables {stats_got.get('raw_tables')} != {tables_count}")
    corpus_inputs = corpus.get("inputs") or {}
    corpus_layouts = corpus_inputs.get("ui_layouts") or {}
    if corpus_layouts != layout_digest:
        corpus_problems.append(
            f"inputs.ui_layouts digest got {layout_digest} expected {corpus_layouts}"
        )
    _add(
        checks,
        "text.corpus_recompute",
        not corpus_problems,
        f"layouts={recomputed['stats']['layout_files']} widgets={recomputed['stats']['widgets']} "
        f"texts_rows={recomputed['stats']['texts_rows']} composite_cps={len(recomputed['composite_codepoints'])} "
        f"digest={layout_digest['digest_sha256'][:16]}.. mismatches={len(corpus_problems)}",
        {
            "stats": recomputed["stats"],
            "single_literal_codepoints": stats_expected["single_literal_codepoints"],
            "size_none_rows": recomputed["size_none_rows"],
            "mismatches": corpus_problems[:20],
        },
    )

    # --- Localization records sanity -------------------------------------
    records = loc.get("records") or []
    record_langs = sorted({str(r.get("lang")) for r in records})
    fm_langs = font_manifest.get("languages") or []
    code_to_id: dict[str, str] = {}
    for L in fm_langs:
        code_to_id[str(L["id"]).lower()] = str(L["id"])
        code_to_id[str(L.get("table_code", L["id"])).lower()] = str(L["id"])
    unmapped_langs = sorted(l for l in record_langs if l.lower() not in code_to_id)
    loc_by_lang: dict[str, dict[str, str]] = {str(L["id"]): {} for L in fm_langs}
    loc_cps: dict[str, set[int]] = {str(L["id"]): set() for L in fm_langs}
    lang_counts: collections.Counter[str] = collections.Counter()
    for rec in records:
        lid = code_to_id.get(str(rec.get("lang", "")).lower())
        if lid is None:
            continue
        key = str(rec.get("key", ""))
        text = rec.get("text")
        if not isinstance(text, str):
            text = ""
        loc_by_lang[lid][key] = text
        loc_cps[lid].update(printable_cps(text))
        lang_counts[lid] += 1
    key_counts = {lid: len(v) for lid, v in sorted(loc_by_lang.items())}
    loc_problems: list[str] = []
    if unmapped_langs:
        loc_problems.append(f"unmapped record languages: {unmapped_langs}")
    if len(records) != 21705 or len(unique_keys) != 1447 or len(fm_langs) != 15:
        loc_problems.append(f"records={len(records)} keys={len(unique_keys)} langs={len(fm_langs)}")
    if any(v != 1447 for v in key_counts.values()):
        loc_problems.append(f"per-language key counts uneven: {key_counts}")
    # Corpus localization + smoke sets vs independent recomputation.
    corpus_lang_diff: dict[str, int] = {}
    for L in fm_langs:
        lid = str(L["id"])
        corpus_set = {int(c) for c in (corpus.get("languages") or {}).get(lid, [])}
        if corpus_set != loc_cps[lid]:
            corpus_lang_diff[lid] = len(corpus_set ^ loc_cps[lid])
            loc_problems.append(f"corpus.languages.{lid} differs by {corpus_lang_diff[lid]} cps")
        smoke_set = printable_cps(str(L.get("smoke_text", "")))
        corpus_smoke = {int(c) for c in (corpus.get("smoke") or {}).get(lid, [])}
        if smoke_set != corpus_smoke:
            loc_problems.append(f"corpus.smoke.{lid} differs")
    _add(
        checks,
        "text.localization_corpus_parity",
        not loc_problems,
        f"records={len(records)} keys={len(unique_keys)} langs={len(fm_langs)} "
        f"corpus_lang_diffs={len(corpus_lang_diff)} problems={len(loc_problems)}",
        {"per_language_keys": key_counts, "problems": loc_problems[:10]},
    )

    # --- UI key usage vs localization table ------------------------------
    ui_row_keys: set[str] = set()
    ui_widget_keys: set[str] = set()
    ui_key_rows = 0
    widget_ste_objects = 0
    literal_rows = 0
    row_kinds: collections.Counter[str] = collections.Counter()
    text_objs: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
    font_refs: collections.Counter[str] = collections.Counter()
    for _rel, doc in layout_docs:
        wmap = {
            w["path"]: w
            for w in (doc.get("widgets") or [])
            if isinstance(w, dict) and isinstance(w.get("path"), str)
        }
        for w in doc.get("widgets") or []:
            if not isinstance(w, dict):
                continue
            if isinstance(w.get("text"), dict):
                text_objs.append((w["text"], w))
                if w["text"].get("history_type") == "StringTableEntry" and w["text"].get("key"):
                    widget_ste_objects += 1
                    ui_widget_keys.add(str(w["text"]["key"]))
            font_obj = w.get("font")
            if isinstance(font_obj, dict):
                name = (font_obj.get("FontObject") or {}).get("name")
                if isinstance(name, str):
                    font_refs[name] += 1
        for row in doc.get("texts") or []:
            if not isinstance(row, dict):
                continue
            row_kinds[str(row.get("history_type"))] += 1
            loc_str = str(row.get("location", ""))
            wp = loc_str[len("widget:") :] if loc_str.startswith("widget:") else None
            if wp and wp.endswith(".Text"):
                wp = wp[:-5]
            widget = wmap.get(wp) if wp else None
            text_objs.append((row, widget))
            if row.get("history_type") == "StringTableEntry":
                ui_key_rows += 1
                if row.get("key"):
                    ui_row_keys.add(str(row["key"]))
            else:
                literal_rows += 1
    ui_keys = ui_row_keys | ui_widget_keys
    missing_keys = sorted(k for k in ui_keys if any(k not in loc_by_lang[lid] for lid in loc_by_lang))
    empty_translations: collections.Counter[str] = collections.Counter()
    for k in ui_keys:
        for lid in loc_by_lang:
            if k in loc_by_lang[lid] and loc_by_lang[lid][k] == "":
                empty_translations[lid] += 1
    loc_map_keys = loc_map.get("key_index") or {}
    not_in_map = sorted(k for k in ui_keys if k not in loc_map_keys)
    ui_key_problems: list[str] = []
    if ui_key_rows != 142:
        ui_key_problems.append(f"StringTableEntry rows {ui_key_rows} != 142")
    if missing_keys:
        ui_key_problems.append(f"{len(missing_keys)} UI keys missing from localization: {missing_keys[:8]}")
    if not_in_map:
        ui_key_problems.append(f"{len(not_in_map)} UI keys missing from localization_map: {not_in_map[:8]}")
    if any(empty_translations.values()):
        ui_key_problems.append(f"empty UI translations: {dict(empty_translations)}")
    _add(
        checks,
        "text.ui_keys_localized",
        not ui_key_problems,
        f"texts_rows={sum(row_kinds.values())} kinds={dict(row_kinds)} "
        f"string_table_rows={ui_key_rows} widget_ste_objects={widget_ste_objects} "
        f"unique_keys={len(ui_keys)} literal_rows={literal_rows}",
        {
            "row_kinds": dict(row_kinds),
            "string_table_rows": ui_key_rows,
            "widget_ste_objects": widget_ste_objects,
            "unique_keys": len(ui_keys),
            "row_keys": len(ui_row_keys),
            "widget_keys": len(ui_widget_keys),
            "key_sample": sorted(ui_keys)[:6],
            "problems": ui_key_problems,
        },
    )

    # --- Referenced font names / wrappers --------------------------------
    wrappers = font_manifest.get("wrappers") or {}
    baked_faces = manifest.get("faces") or {}
    unbaked = manifest.get("unbaked_faces") or {}
    font_problems: list[str] = []
    face_of_name: dict[str, str] = {}
    for name in sorted(font_refs):
        if name == "Font_Main":
            face_of_name[name] = "composite:main"
        elif name == "Font_Heading":
            face_of_name[name] = "composite:heading"
        elif name in wrappers:
            fid = str(wrappers[name])
            face_of_name[name] = fid
            if fid not in baked_faces and fid not in unbaked:
                font_problems.append(f"wrapper {name} -> unknown face {fid}")
        else:
            font_problems.append(f"layout references unmapped font name {name!r}")
    _add(
        checks,
        "text.font_references",
        not font_problems,
        f"distinct_font_names={len(font_refs)} composite=2 wrappers={len(font_refs) - sum(1 for n in font_refs if n in ('Font_Main', 'Font_Heading'))} "
        f"problems={len(font_problems)}",
        {"fonts": dict(sorted(font_refs.items())), "problems": font_problems},
    )

    # --- Glyph resolution for real UI strings ----------------------------
    glyph_sets: dict[tuple[str, int], set[int]] = {}
    for fid, frec in baked_faces.items():
        for sk, srec in frec["sizes"].items():
            glyph_sets[(fid, int(sk))] = {int(g[0]) for g in srec["glyphs"]}
    tiers = {
        "main": [int(v) for v in manifest["tiers"]["main_q4"]],
        "heading": [int(v) for v in manifest["tiers"]["heading_q4"]],
    }
    stacks_by_lang_role: dict[tuple[str, str], list[str]] = {}
    for L in fm_langs:
        lid = str(L["id"])
        for role in ROLE_KEYS:
            entries = ((font_manifest.get("stacks") or {}).get(role) or {}).get(str(L["stack_key"]))
            stacks_by_lang_role[(lid, role)] = [str(e["face"]) for e in (entries or [])]
    single_faces_all = set(single_role_faces(font_manifest))
    tiers_single = {
        fid: sorted(int(sk) for sk in (baked_faces.get(fid) or {}).get("sizes", {}).keys())
        for fid in single_faces_all
    }

    def composite_ok(role: str, stack_key: str, cp: int) -> bool:
        entries = ((font_manifest.get("stacks") or {}).get(role) or {}).get(stack_key) or []
        for e in entries:
            fid = str(e["face"])
            if role not in (baked_faces.get(fid, {}).get("roles") or []):
                continue
            if all(cp in glyph_sets.get((fid, sq), set()) for sq in tiers[role]):
                return True
        return False

    def single_ok(fid: str, cp: int, sq: int | None) -> bool:
        sizes = [sq] if sq is not None else tiers_single.get(fid, [])
        if not sizes:
            return False
        return all(cp in glyph_sets.get((fid, s), set()) for s in sizes)

    ui_string_stats: dict[str, Any] = {}
    resolution_problems: list[str] = []
    total_ui_strings = 0
    total_ui_chars = 0
    for L in fm_langs:
        lid = str(L["id"])
        stack_key = str(L["stack_key"])
        strings_checked = 0
        chars = 0
        cps_used: set[int] = set()
        missing_by_kind: collections.Counter[str] = collections.Counter()
        missing_samples: list[str] = []
        for obj, widget in text_objs:
            history = obj.get("history_type")
            key = obj.get("key")
            if history == "StringTableEntry" and key:
                if key not in loc_by_lang[lid]:
                    missing_by_kind["key_not_found"] += 1
                    if len(missing_samples) < 6:
                        missing_samples.append(f"key {key} not in {lid}")
                    continue
                text = loc_by_lang[lid][key]
            else:
                text = literal_string_from_text(obj)
            if not text:
                continue
            strings_checked += 1
            chars += len(text)
            cps = printable_cps(text)
            cps_used.update(cps)
            font_obj = widget.get("font") if isinstance(widget, dict) and isinstance(widget.get("font"), dict) else {}
            name = (font_obj.get("FontObject") or {}).get("name") if isinstance(font_obj, dict) else None
            category, sfid = classify_font_name(name, font_manifest)
            if category == "single" and sfid is not None and sfid in single_faces_all:
                size = font_obj.get("Size") if isinstance(font_obj, dict) else None
                sq = px_to_q4(float(size)) if size is not None else None
                for cp in sorted(cps):
                    if not single_ok(sfid, cp, sq):
                        missing_by_kind[f"single:{sfid}"] += 1
                        if len(missing_samples) < 6:
                            missing_samples.append(f"{sfid}@{sq} U+{cp:04X}")
            else:
                role = "heading" if category == "composite_heading" else "main"
                for cp in sorted(cps):
                    if not composite_ok(role, stack_key, cp):
                        missing_by_kind[f"{role}:stack={stack_key}"] += 1
                        if len(missing_samples) < 6:
                            missing_samples.append(f"{role} U+{cp:04X} ({lid})")
        ui_string_stats[lid] = {
            "strings_checked": strings_checked,
            "chars": chars,
            "unique_codepoints": len(cps_used),
            "missing": sum(missing_by_kind.values()),
        }
        total_ui_strings += strings_checked
        total_ui_chars += chars
        if missing_by_kind:
            resolution_problems.append(f"{lid}: {dict(missing_by_kind)} {missing_samples}")

    # All localization table strings x 15 languages through both composite
    # stacks (full 1447 keys per language).
    loc_strings_checked = 0
    loc_missing = 0
    loc_missing_samples: list[str] = []
    for L in fm_langs:
        lid = str(L["id"])
        stack_key = str(L["stack_key"])
        for key, text in loc_by_lang[lid].items():
            if not text:
                continue
            loc_strings_checked += 1
            for cp in printable_cps(text):
                for role in ROLE_KEYS:
                    if not composite_ok(role, stack_key, cp):
                        loc_missing += 1
                        if len(loc_missing_samples) < 8:
                            loc_missing_samples.append(f"{lid}/{key} {role} U+{cp:04X}")
    if loc_missing:
        resolution_problems.append(
            f"localization table glyph misses={loc_missing}: {loc_missing_samples}"
        )
    _add(
        checks,
        "text.glyph_resolution",
        not resolution_problems and loc_missing == 0,
        f"per-language UI strings={total_ui_strings} chars={total_ui_chars}; "
        f"all localization strings checked={loc_strings_checked} missing={loc_missing}; "
        f"language_problems={len(resolution_problems)}",
        {
            "per_language": ui_string_stats,
            "loc_strings_checked": loc_strings_checked,
            "loc_missing": loc_missing,
            "problems": resolution_problems[:10],
        },
    )

    artifacts = {
        "localization_long": {"sha256": sha256_file(loc_path), "bytes": loc_path.stat().st_size},
        "font_manifest": {"sha256": sha256_file(font_manifest_path), "bytes": font_manifest_path.stat().st_size},
        "layouts_digest": layout_digest,
    }
    return _result(checks, {"artifacts": artifacts})


# ---------------------------------------------------------------------------
# Capture / evidence parity
# ---------------------------------------------------------------------------


def compare_capture_evidence(
    fresh: dict[str, Any], golden: dict[str, Any]
) -> dict[str, Any]:
    """Return field-level differences between fresh and golden evidence."""
    result: dict[str, Any] = {
        "capture_diffs": [],
        "p02_diffs": [],
        "quad_diffs": [],
        "summary_diff": fresh.get("summary") != golden.get("summary"),
        "generator_diff": fresh.get("generator") != golden.get("generator"),
        "input_diffs": {},
    }
    if fresh.get("summary") != golden.get("summary"):
        result["capture_diffs"].append(
            f"summary: fresh={fresh.get('summary')} golden={golden.get('summary')}"
        )
    if fresh.get("generator") != golden.get("generator"):
        result["capture_diffs"].append(f"generator: {fresh.get('generator')!r} != {golden.get('generator')!r}")
    # Inputs are expected to differ only by workspace paths.
    fi = fresh.get("inputs") or {}
    gi = golden.get("inputs") or {}
    for key in sorted(set(fi) | set(gi)):
        if fi.get(key) != gi.get(key):
            result["input_diffs"][key] = {"fresh": fi.get(key), "golden": gi.get(key)}

    fcap = {str(c.get("name")): c for c in fresh.get("captures") or []}
    gcap = {str(c.get("name")): c for c in golden.get("captures") or []}
    if set(fcap) != set(gcap):
        result["capture_diffs"].append(
            f"frame names differ: missing={sorted(set(gcap) - set(fcap))} extra={sorted(set(fcap) - set(gcap))}"
        )
    for name in sorted(set(fcap) & set(gcap)):
        a, b = fcap[name], gcap[name]
        for key in sorted(set(a) | set(b)):
            if a.get(key) != b.get(key):
                result["capture_diffs"].append(
                    f"{name}.{key}: fresh={json.dumps(a.get(key), sort_keys=True)[:160]} "
                    f"golden={json.dumps(b.get(key), sort_keys=True)[:160]}"
                )

    def compare_pairs(key: str, diffs: list[str]) -> None:
        fa = {str(x.get("name")): x for x in fresh.get(key) or []}
        ga = {str(x.get("name")): x for x in golden.get(key) or []}
        if set(fa) != set(ga):
            diffs.append(f"{key}: names differ")
        for name in sorted(set(fa) & set(ga)):
            a, b = fa[name], ga[name]
            for field in sorted(set(a) | set(b)):
                if field == "pair_line":
                    continue
                if a.get(field) != b.get(field):
                    diffs.append(f"{key}[{name}].{field} differs")

    compare_pairs("p02_parity", result["p02_diffs"])
    compare_pairs("quad_vs_d04", result["quad_diffs"])
    return result


def check_capture_invariants(
    evidence: dict[str, Any], font_manifest: dict[str, Any]
) -> tuple[dict[str, Any], list[str]]:
    """Runtime invariants over all fresh capture frames."""
    problems: list[str] = []
    captures = evidence.get("captures") or []
    allowed_stacks = {"main", "heading"} | set(single_role_faces(font_manifest))
    stacks_used: collections.Counter[str] = collections.Counter()
    totals: collections.Counter[str] = collections.Counter()
    zero_stats = (
        "glyph_page_failures",
        "text_missing_glyphs",
        "text_missing_boxes",
        "placeholders",
        "unresolved",
        "upload_failures",
        "text_replacement_glyphs",
    )
    zero_library = (
        "lookup_misses",
        "read_failures",
        "decode_failures",
        "upload_failures",
    )
    for c in captures:
        name = c.get("name")
        stats = c.get("stats") or {}
        library = c.get("library") or {}
        fonts = c.get("fonts") or {}
        for key in zero_stats:
            if int(stats.get(key, 0)) != 0:
                problems.append(f"{name}: stats.{key}={stats.get(key)}")
            totals[key] += int(stats.get(key, 0))
        totals["glyph_quads"] += int(stats.get("glyph_quads", 0))
        totals["text_blocks"] += int(stats.get("text_blocks", 0))
        totals["visited"] += int(stats.get("visited", 0))
        for key in zero_library:
            if int(library.get(key, 0)) != 0:
                problems.append(f"{name}: library.{key}={library.get(key)}")
        if int(library.get("index_entries", 0)) != 91:
            problems.append(f"{name}: library.index_entries={library.get('index_entries')}")
        if int(fonts.get("page_failures", 0)) != 0:
            problems.append(f"{name}: fonts.page_failures={fonts.get('page_failures')}")
        if int(fonts.get("pages_loaded", 0)) != int(fonts.get("pages_requested", 0)):
            problems.append(f"{name}: fonts pages loaded != requested")
        totals["pages_requested"] += int(fonts.get("pages_requested", 0))
        totals["pages_loaded"] += int(fonts.get("pages_loaded", 0))
        if c.get("unresolved_resources"):
            problems.append(f"{name}: unresolved_resources non-empty")
        for stack in c.get("font_stacks_used") or []:
            stacks_used[str(stack)] += 1
            if str(stack) not in allowed_stacks:
                problems.append(f"{name}: unexpected font stack {stack!r}")
        if int(stats.get("text_blocks", 0)) > 0 and not c.get("font_stacks_used"):
            problems.append(f"{name}: text blocks drawn without a font stack")
    if len(captures) != 29:
        problems.append(f"capture count {len(captures)} != 29")
    return {
        "captures": len(captures),
        "font_stacks_used": dict(sorted(stacks_used.items())),
        "totals": dict(sorted(totals.items())),
    }, problems


def _find_first(base: Path, candidates: Iterable[str]) -> Path | None:
    for rel in candidates:
        path = base / rel
        if path.is_file():
            return path
    return None


def cmd_captures(
    repo: Path,
    golden_evidence: Path,
    fresh_evidence: Path | None,
    captures_dir: Path | None,
    font_manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    if not golden_evidence.is_file():
        _add(checks, "captures.golden_present", False, f"golden evidence missing: {golden_evidence}")
        return _result(checks)
    if fresh_evidence is None or not fresh_evidence.is_file():
        _add(
            checks,
            "captures.fresh_present",
            False,
            f"fresh evidence missing: {fresh_evidence}",
        )
        return _result(checks)
    if font_manifest is None:
        fm_path = repo / "data" / "ui" / "font_manifest.json"
        if not fm_path.is_file():
            _add(checks, "captures.font_manifest", False, f"missing {fm_path}")
            return _result(checks)
        font_manifest = load_json(fm_path)
    golden = load_json(golden_evidence)
    fresh = load_json(fresh_evidence)
    artifacts = {
        "golden_evidence": {"sha256": sha256_file(golden_evidence), "bytes": golden_evidence.stat().st_size},
        "fresh_evidence": {"sha256": sha256_file(fresh_evidence), "bytes": fresh_evidence.stat().st_size},
    }

    diff = compare_capture_evidence(fresh, golden)
    _add(
        checks,
        "captures.frames_match_golden",
        not diff["capture_diffs"] and not diff["summary_diff"] and not diff["generator_diff"],
        f"frames={len(fresh.get('captures') or [])} capture_diffs={len(diff['capture_diffs'])} "
        f"summary_match={not diff['summary_diff']} generator_match={not diff['generator_diff']}",
        {
            "summary": fresh.get("summary"),
            # Inputs are workspace paths; only record which keys differ so the
            # evidence JSON stays machine independent.
            "input_diff_keys": sorted(diff["input_diffs"].keys()),
            "diffs": diff["capture_diffs"][:12],
        },
    )
    _add(
        checks,
        "captures.p02_parity_match_golden",
        not diff["p02_diffs"],
        f"pairs={len(fresh.get('p02_parity') or [])} diffs={len(diff['p02_diffs'])} "
        f"pass={sum(1 for p in fresh.get('p02_parity') or [] if p.get('verdict') == 'PASS')}",
        {"diffs": diff["p02_diffs"][:8]},
    )
    _add(
        checks,
        "captures.quad_vs_d04_match_golden",
        not diff["quad_diffs"],
        f"pairs={len(fresh.get('quad_vs_d04') or [])} diffs={len(diff['quad_diffs'])}",
        {"diffs": diff["quad_diffs"][:8]},
    )

    inv, inv_problems = check_capture_invariants(fresh, font_manifest)
    _add(
        checks,
        "captures.runtime_invariants",
        not inv_problems,
        f"captures={inv['captures']} glyph_quads={inv['totals'].get('glyph_quads')} "
        f"text_blocks={inv['totals'].get('text_blocks')} pages={inv['totals'].get('pages_loaded')}"
        f"/{inv['totals'].get('pages_requested')} stacks={inv['font_stacks_used']} problems={len(inv_problems)}",
        {"totals": inv["totals"], "font_stacks_used": inv["font_stacks_used"], "problems": inv_problems[:12]},
    )

    quad_problems: list[str] = []
    quad_details: list[dict[str, Any]] = []
    for q in fresh.get("quad_vs_d04") or []:
        metrics = q.get("metrics") or {}
        quad_details.append(
            {
                "name": q.get("name"),
                "verdict": q.get("verdict"),
                "changed_pixel_fraction": metrics.get("changed_pixel_fraction"),
                "max_abs_diff": metrics.get("max_abs_diff"),
                "mae_rgb": metrics.get("mae_rgb"),
            }
        )
        if q.get("verdict") != "PASS" or q.get("failure_reasons"):
            quad_problems.append(f"{q.get('name')}: verdict={q.get('verdict')} reasons={q.get('failure_reasons')}")
        if float(metrics.get("changed_pixel_fraction", 1.0)) != 0.0:
            quad_problems.append(f"{q.get('name')}: changed_pixel_fraction={metrics.get('changed_pixel_fraction')}")
    if len(fresh.get("quad_vs_d04") or []) != 3:
        quad_problems.append("expected 3 quad-vs-d04 pairs")
    _add(
        checks,
        "captures.quad_vs_d04_pass",
        not quad_problems,
        f"pairs={len(quad_details)} pass={sum(1 for d in quad_details if d['verdict'] == 'PASS')} "
        f"changed_pixel_fraction=0.0 for all={not any((d['changed_pixel_fraction'] or 0) != 0.0 for d in quad_details)} "
        f"max_abs_diff={[d['max_abs_diff'] for d in quad_details]}",
        {"pairs": quad_details, "problems": quad_problems},
    )

    # Optional: verify capture files on disk match evidence hashes/sizes.
    if captures_dir is not None and captures_dir.is_dir():
        disk_problems: list[str] = []
        checked = 0
        for c in fresh.get("captures") or []:
            name = str(c.get("name"))
            png = captures_dir / f"{name}.png"
            js = captures_dir / f"{name}.json"
            if not png.is_file() or not js.is_file():
                disk_problems.append(f"{name}: missing png/json in {captures_dir}")
                continue
            checked += 1
            if png.stat().st_size != int(c.get("png_bytes", -1)) or sha256_file(png) != c.get("png_sha256"):
                disk_problems.append(f"{name}: png hash/size mismatch")
            if sha256_file(js) != c.get("json_sha256"):
                disk_problems.append(f"{name}: json sha mismatch")
        _add(
            checks,
            "captures.files_on_disk",
            not disk_problems and checked == len(fresh.get("captures") or []),
            f"verified {checked}/{len(fresh.get('captures') or [])} capture png+json files, problems={len(disk_problems)}",
            {"problems": disk_problems[:10]},
        )
    return _result(checks, {"artifacts": artifacts})


# ---------------------------------------------------------------------------
# Replay golden checks
# ---------------------------------------------------------------------------


def replay_golden_checks(
    replay_dir: Path, reference_repo: Path | None = None, repo: Path | None = None
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Check fresh pipeline artifacts under replay_dir against GOLDEN."""
    checks: list[dict[str, Any]] = []
    artifacts: dict[str, Any] = {}
    replays: dict[str, Any] = {}

    def locate(rel_candidates: Iterable[str]) -> Path | None:
        return _find_first(replay_dir, rel_candidates)

    def check_file(
        cid: str,
        golden: dict[str, Any],
        rel_candidates: Iterable[str],
        label: str,
    ) -> Path | None:
        path = locate(rel_candidates)
        if path is None:
            _add(checks, cid, False, f"missing replay artifact {label} under {replay_dir}")
            return None
        data = path.read_bytes()
        digest = sha256_bytes(data)
        artifacts[label] = {"sha256": digest, "bytes": len(data)}
        ok = digest == golden["sha256"] and len(data) == golden["bytes"]
        _add(
            checks,
            cid,
            ok,
            f"{label}: {len(data)} B sha256={digest[:16]}.. expected {golden['bytes']} B {golden['sha256'][:16]}..",
        )
        return path

    # --- texture inventory -------------------------------------------------
    tex_inv_path = check_file(
        "replay.texture_inventory",
        GOLDEN["texture_inventory"],
        ("pipeline/texture_inventory.json", "textures/texture_inventory.json", "texture_inventory.json"),
        "texture_inventory",
    )
    if tex_inv_path is not None:
        inv = load_json(tex_inv_path)
        summary = inv.get("summary") or {}
        inv_problems = [
            f"{k}: got {summary.get(k)!r} expected {v!r}"
            for k, v in GOLDEN["texture_inventory"]["summary"].items()
            if summary.get(k) != v
        ]
        _add(
            checks,
            "replay.texture_inventory_summary",
            not inv_problems,
            f"textures={summary.get('texture_assets')} extracted={summary.get('extracted')} "
            f"skipped={summary.get('skipped')} failed={summary.get('failed')} files={summary.get('output_files')} "
            f"bytes={summary.get('output_bytes')}",
            {"problems": inv_problems},
        )
        replays["texture_inventory_summary"] = {
            k: summary.get(k) for k in GOLDEN["texture_inventory"]["summary"]
        }
        # The compact/pretty JSON serialization of the inventory differs from
        # the committed repo copy; verify semantic equality instead.
        ref_inv = reference_repo / "analysis" / "textures" / "texture_inventory.json" if reference_repo else None
        if ref_inv is not None and ref_inv.is_file():
            semantic = load_json(ref_inv) == inv
            _add(
                checks,
                "replay.texture_inventory_semantic_parity",
                semantic,
                f"fresh inventory semantically equal to committed analysis/textures/texture_inventory.json={semantic}",
            )
            replays["texture_inventory_semantic_parity"] = semantic

    # --- font inventory ----------------------------------------------------
    font_inv_path = check_file(
        "replay.font_inventory",
        GOLDEN["font_inventory"],
        ("pipeline/font_inventory.json", "fonts/font_inventory.json", "font_inventory.json"),
        "font_inventory",
    )
    if font_inv_path is not None:
        fi = load_json(font_inv_path)
        summary = fi.get("summary") or {}
        fi_problems = [
            f"summary.{k}: got {summary.get(k)!r} expected {v!r}"
            for k, v in GOLDEN["font_inventory"]["summary"].items()
            if summary.get(k) != v
        ]
        by_source = summary.get("font_files_by_source") or {}
        for k, v in GOLDEN["font_inventory"]["font_files_by_source"].items():
            if by_source.get(k) != v:
                fi_problems.append(f"font_files_by_source.{k}: got {by_source.get(k)!r} expected {v!r}")
        _add(
            checks,
            "replay.font_inventory_summary",
            not fi_problems,
            f"font_files={summary.get('font_files_total')} unique={summary.get('unique_font_payloads_by_font_data_sha256')} "
            f"parse_ok={summary.get('fonttools_parse_ok')} render_ok={summary.get('freetype_render_ok')} "
            f"by_source={by_source}",
            {"problems": fi_problems},
        )
        replays["font_inventory_summary"] = {
            "font_files_total": summary.get("font_files_total"),
            "unique_font_payloads": summary.get("unique_font_payloads_by_font_data_sha256"),
            "by_source": by_source,
        }

    # --- atlas JSON artifacts ---------------------------------------------
    check_file(
        "replay.font_atlas_manifest",
        GOLDEN["font_atlas_manifest"],
        ("pipeline/font_atlas_manifest.json", "font_atlas_manifest.json"),
        "font_atlas_manifest",
    )
    check_file(
        "replay.font_atlas_fragment",
        GOLDEN["font_atlas_fragment"],
        ("pipeline/font_atlas_fragment.json", "font_atlas_fragment.json"),
        "font_atlas_fragment",
    )
    check_file(
        "replay.font_atlas_coverage",
        GOLDEN["font_atlas_coverage"],
        ("pipeline/font_atlas_coverage.json", "font_atlas_coverage.json"),
        "font_atlas_coverage",
    )
    # The corpus is an input to the bake (it stays committed, not copied into
    # the replay output directory). Verify the committed file and the manifest
    # inputs binding to it and to the font manifest.
    corpus_path = (reference_repo or repo) / "analysis" / "fonts" / "font_atlas_corpus.json"
    if not corpus_path.is_file():
        _add(checks, "replay.font_atlas_corpus", False, f"missing committed corpus {corpus_path}")
    else:
        cbytes = corpus_path.read_bytes()
        csha = sha256_bytes(cbytes)
        ok = csha == GOLDEN["font_atlas_corpus"]["sha256"] and len(cbytes) == GOLDEN["font_atlas_corpus"]["bytes"]
        artifacts["font_atlas_corpus"] = {"sha256": csha, "bytes": len(cbytes)}
        _add(
            checks,
            "replay.font_atlas_corpus",
            ok,
            f"font_atlas_corpus: {len(cbytes)} B sha256={csha[:16]}.. expected "
            f"{GOLDEN['font_atlas_corpus']['bytes']} B {GOLDEN['font_atlas_corpus']['sha256'][:16]}..",
        )
        mpath = locate(("pipeline/font_atlas_manifest.json", "font_atlas_manifest.json"))
        if mpath is not None:
            minputs = (load_json(mpath).get("inputs") or {})
            fm_path = (reference_repo or repo) / "data" / "ui" / "font_manifest.json"
            fm_sha = sha256_file(fm_path) if fm_path.is_file() else ""
            fm_bytes = fm_path.stat().st_size if fm_path.is_file() else -1
            cin = minputs.get("corpus") or {}
            fin = minputs.get("font_manifest") or {}
            inp_ok = (
                cin.get("sha256") == csha
                and int(cin.get("bytes", -1)) == len(cbytes)
                and fin.get("sha256") == fm_sha
                and int(fin.get("bytes", -1)) == fm_bytes
            )
            _add(
                checks,
                "replay.manifest_inputs_binding",
                inp_ok,
                f"manifest inputs bind corpus {str(cin.get('sha256'))[:12]}.. and font_manifest {str(fin.get('sha256'))[:12]}..",
            )

    # --- texture fragment --------------------------------------------------
    tf_path = check_file(
        "replay.texture_fragment",
        GOLDEN["texture_fragment"],
        ("pipeline/texture_fragment.json", "texture_fragment.json"),
        "texture_fragment",
    )
    if tf_path is not None:
        tf = load_json(tf_path)
        entries = tf.get("entries") or []
        expected_entries = GOLDEN["texture_fragment"]["entries"]
        _add(
            checks,
            "replay.texture_fragment_entries",
            len(entries) == expected_entries,
            f"entries={len(entries)} expected={expected_entries}",
        )
        replays["texture_fragment_entries"] = len(entries)

    # --- ui texture index --------------------------------------------------
    ui_idx_path = check_file(
        "replay.ui_texture_index",
        GOLDEN["ui_texture_index"],
        ("pipeline/ui_texture_index.json", "ui_texture_index.json"),
        "ui_texture_index",
    )
    if ui_idx_path is not None:
        idx = load_json(ui_idx_path)
        summ = idx.get("summary") or {}
        problems = []
        for key in ("entries", "layout_textures", "resolved"):
            if summ.get(key) != GOLDEN["ui_texture_index"][key]:
                problems.append(f"summary.{key}={summ.get(key)!r}")
        if summ.get("unresolved") not in (0, None):
            problems.append(f"summary.unresolved={summ.get('unresolved')!r}")
        _add(
            checks,
            "replay.ui_texture_index_summary",
            not problems,
            f"entries={summ.get('entries')} layout_textures={summ.get('layout_textures')} "
            f"resolved={summ.get('resolved')} unresolved={summ.get('unresolved')}",
            {"problems": problems},
        )
        replays["ui_texture_index_summary"] = {
            k: summ.get(k) for k in ("entries", "layout_textures", "resolved", "unresolved")
        }

    # --- bundle ------------------------------------------------------------
    bmanifest_path = check_file(
        "replay.bundle_manifest",
        GOLDEN["bundle_manifest"],
        ("bundle/manifest.json",),
        "bundle_manifest",
    )
    check_file(
        "replay.bundle_sha256sums",
        GOLDEN["bundle_sha256sums"],
        ("bundle/SHA256SUMS",),
        "bundle_sha256sums",
    )
    pack_problems: list[str] = []
    pack_details: dict[str, Any] = {}
    for name, (entries_n, size, digest) in GOLDEN["bundle_packs"].items():
        ppath = replay_dir / "bundle" / "packs" / f"{name}.dgpack"
        if not ppath.is_file():
            pack_problems.append(f"missing pack {name}.dgpack")
            continue
        pd = ppath.read_bytes()
        pdsha = sha256_bytes(pd)
        pack_details[name] = {"entries": entries_n, "bytes": len(pd), "sha256": pdsha}
        if len(pd) != size or pdsha != digest:
            pack_problems.append(f"{name}.dgpack: {len(pd)} B {pdsha[:16]}.. != {size} B {digest[:16]}..")
    _add(
        checks,
        "replay.bundle_packs",
        not pack_problems and len(pack_details) == 5,
        f"packs={len(pack_details)}/5 total_pack_bytes={sum(v['bytes'] for v in pack_details.values())} "
        f"problems={len(pack_problems)}",
        {"packs": pack_details, "problems": pack_problems},
    )
    if bmanifest_path is not None:
        bm = load_json(bmanifest_path)
        entries = bm.get("entries") or []
        total_entry_bytes = sum(int(e.get("size", 0)) for e in entries)
        m_problems: list[str] = []
        if len(entries) != GOLDEN["bundle_manifest"]["entries"]:
            m_problems.append(f"entries={len(entries)} expected {GOLDEN['bundle_manifest']['entries']}")
        if total_entry_bytes != GOLDEN["bundle_manifest"]["entry_bytes"]:
            m_problems.append(
                f"total_entry_bytes={total_entry_bytes} expected {GOLDEN['bundle_manifest']['entry_bytes']}"
            )
        pack_ids = sorted(p.get("id") for p in bm.get("packs") or [])
        if pack_ids != sorted(GOLDEN["bundle_packs"].keys()):
            m_problems.append(f"pack ids {pack_ids}")
        _add(
            checks,
            "replay.bundle_manifest_counts",
            not m_problems,
            f"entries={len(entries)} entry_bytes={total_entry_bytes} packs={pack_ids}",
            {"problems": m_problems},
        )
        replays["bundle_manifest_counts"] = {"entries": len(entries), "entry_bytes": total_entry_bytes}
        # The committed analysis/bundle/manifest.json is a historical larger
        # bundle (2633 entries / 10 packs) and is intentionally not compared.

    # --- optional reference repo semantic parity --------------------------
    if reference_repo is not None:
        ref_pairs = [
            ("texture_fragment", "analysis/textures/texture_fragment.json", "texture_fragment.json"),
            ("font_atlas_manifest", "analysis/fonts/font_atlas_manifest.json", "font_atlas_manifest.json"),
            ("font_atlas_fragment", "analysis/fonts/font_atlas_fragment.json", "font_atlas_fragment.json"),
            ("font_atlas_coverage", "analysis/fonts/font_atlas_coverage.json", "font_atlas_coverage.json"),
        ]
        ref_ok = True
        ref_detail = []
        for label, ref_rel, _name in ref_pairs:
            ref_path = reference_repo / ref_rel
            fresh_path = locate(
                (f"pipeline/{_name}", f"fonts/{_name}" if "font" in _name else f"textures/{_name}", _name)
            )
            if not ref_path.is_file() or fresh_path is None:
                ref_ok = False
                ref_detail.append(f"{label}: reference/fresh missing")
                continue
            if sha256_file(ref_path) != sha256_file(fresh_path):
                ref_ok = False
                ref_detail.append(f"{label}: sha differs from reference repo")
        _add(
            checks,
            "replay.reference_repo_bytes_identical",
            ref_ok,
            f"compact JSON artifacts byte-identical to reference repo: {ref_ok}",
            {"problems": ref_detail},
        )

    return checks, artifacts, replays


def cmd_replay(repo: Path, replay_dir: Path, reference_repo: Path | None) -> dict[str, Any]:
    checks, artifacts, replays = replay_golden_checks(replay_dir, reference_repo or repo, repo)
    return _result(checks, {"artifacts": artifacts, "replays": replays})


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "commands",
        nargs="*",
        choices=("atlas", "text", "captures", "replay", "all"),
        default=[],
        help="checks to run (default: all)",
    )
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="repo root (default: cwd)")
    parser.add_argument(
        "--atlas-dir",
        type=Path,
        default=None,
        help="directory holding font_atlas_manifest/fragment/coverage/corpus.json (default: <repo>/analysis/fonts)",
    )
    parser.add_argument(
        "--pages-dir",
        type=Path,
        default=None,
        help="directory holding font_atlas_NNN.r8 pages (default: C:/dgps4-cache/analysis/fonts/atlas or <atlas-dir>/atlas)",
    )
    parser.add_argument(
        "--golden-evidence",
        type=Path,
        default=None,
        help="committed golden p22 capture evidence JSON (default: <repo>/analysis/ui/runtime/p22_capture_evidence.json)",
    )
    parser.add_argument("--fresh-evidence", type=Path, default=None, help="freshly generated p22 capture evidence JSON")
    parser.add_argument("--captures-dir", type=Path, default=None, help="directory with fresh capture PNG/JSON files")
    parser.add_argument("--replay-dir", type=Path, default=None, help="fresh pipeline replay artifact directory")
    parser.add_argument(
        "--reference-repo",
        type=Path,
        default=None,
        help="optional reference checkout whose committed artifacts are compared (default: --repo)",
    )
    parser.add_argument("--out", type=Path, default=None, help="write evidence JSON to this path")
    parser.add_argument("--json", action="store_true", help="print evidence JSON to stdout")
    parser.add_argument("--quiet", action="store_true", help="suppress per-check PASS/FAIL lines")
    parser.add_argument("--strict", action="store_true", help="exit 1 when any check fails")
    return parser


def _resolve_defaults(args: argparse.Namespace) -> None:
    args.repo = args.repo.resolve()
    if args.atlas_dir is None:
        args.atlas_dir = args.repo / "analysis" / "fonts"
    args.atlas_dir = args.atlas_dir.resolve()
    if args.pages_dir is None:
        cache_pages = Path("C:/dgps4-cache/analysis/fonts/atlas")
        args.pages_dir = cache_pages if cache_pages.is_dir() else (args.atlas_dir / "atlas")
    args.pages_dir = args.pages_dir.resolve()
    if args.golden_evidence is None:
        args.golden_evidence = args.repo / "analysis" / "ui" / "runtime" / "p22_capture_evidence.json"
    args.golden_evidence = args.golden_evidence.resolve()
    if args.fresh_evidence is None and args.replay_dir is not None:
        found = _find_first(
            args.replay_dir,
            (
                "evidence/p22_capture_evidence.json",
                "p22_capture_evidence.json",
                "p22_capture_evidence_a17.json",
            ),
        )
        if found is not None:
            args.fresh_evidence = found
    if args.fresh_evidence is not None:
        args.fresh_evidence = args.fresh_evidence.resolve()
    if args.captures_dir is None and args.replay_dir is not None:
        cap = args.replay_dir / "captures"
        if cap.is_dir():
            args.captures_dir = cap
    if args.captures_dir is not None:
        args.captures_dir = args.captures_dir.resolve()
    if args.replay_dir is not None:
        args.replay_dir = args.replay_dir.resolve()
    if args.reference_repo is not None:
        args.reference_repo = args.reference_repo.resolve()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _resolve_defaults(args)
    commands = list(args.commands) or ["all"]
    if "all" in commands:
        commands = ["atlas", "text", "captures", "replay"]

    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "tool": TOOL,
        "task": "p18",
        "agent": "agent-17",
        "commands": commands,
        "checks": [],
    }

    def run_command(name: str) -> dict[str, Any]:
        if name == "atlas":
            return cmd_atlas(args.repo, args.atlas_dir, args.pages_dir)
        if name == "text":
            return cmd_text(args.repo, args.atlas_dir, args.pages_dir)
        if name == "captures":
            if args.fresh_evidence is None:
                checks: list[dict[str, Any]] = []
                _add(checks, "captures.fresh_present", False, "no --fresh-evidence supplied and none found in replay dir")
                return _result(checks)
            return cmd_captures(args.repo, args.golden_evidence, args.fresh_evidence, args.captures_dir)
        if name == "replay":
            if args.replay_dir is None:
                checks = []
                _add(checks, "replay.replay_dir", False, "no --replay-dir supplied")
                return _result(checks)
            return cmd_replay(args.repo, args.replay_dir, args.reference_repo)
        raise SystemExit(f"unknown command {name}")

    sections: dict[str, Any] = {}
    artifacts: dict[str, Any] = {}
    for name in commands:
        result = run_command(name)
        sections[name] = result
        if result.get("artifacts"):
            artifacts[name] = result["artifacts"]
        for check in result["checks"]:
            evidence["checks"].append(check)
            if not args.quiet:
                mark = "PASS" if check["ok"] else "FAIL"
                print(f"[{mark}] {check['id']}: {check['detail']}", flush=True)

    passed = sum(1 for c in evidence["checks"] if c["ok"])
    evidence["summary"] = {
        "checks_total": len(evidence["checks"]),
        "checks_passed": passed,
        "checks_failed": len(evidence["checks"]) - passed,
        "all_ok": passed == len(evidence["checks"]),
    }
    evidence["sections"] = sections
    evidence["artifacts"] = artifacts

    text = json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        if not args.quiet:
            print(f"wrote {args.out} ({len(text.encode('utf-8'))} bytes)")
    if args.json:
        print(text, end="")
    if not args.quiet:
        print(
            f"summary: {json.dumps(evidence['summary'], sort_keys=True)}",
            flush=True,
        )
    if args.strict and not evidence["summary"]["all_ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
