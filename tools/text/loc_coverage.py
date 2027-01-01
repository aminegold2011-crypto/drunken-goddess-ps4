#!/usr/bin/env python3
"""Font glyph coverage check for localization tables.

Uses the x03 font stack manifest (``data/ui/font_manifest.json``) and a compact
per-face cmap range manifest (``data/ui/font_cmap_ranges.json``, schema
``dg.font-cmaps/1``) derived from e07's ``fonts_audit.json``. The cmap manifest
can also be generated directly from ``fonts_audit.json`` with
``--generate-cmap``.

For every table language and every role stack (``main``/``heading``), the tool
collects the Unicode codepoints used by that language's translations (skipping
C0/C1/DEL control characters such as U+000A), resolves the stack in order and
reports which face covers which codepoints and any missing glyphs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import loc_compile  # noqa: E402

CMAP_SCHEMA = "dg.font-cmaps/1"
COVERAGE_SCHEMA = "dg.loc-coverage/1"
GENERATOR_VERSION = "1.0"
CMAP_ENCODING = (
    "comma-separated inclusive hex intervals (upper-case, no U+ prefix): "
    "'START' or 'START..END'; sorted ascending, non-overlapping"
)


class CoverageProblem(Exception):
    pass


# ---------------------------------------------------------------------------
# Range helpers
# ---------------------------------------------------------------------------


def _is_control_cp(cp: int) -> bool:
    return cp < 0x20 or 0x7F <= cp <= 0x9F


def merge_intervals(codepoints: Iterable[int]) -> List[Tuple[int, int]]:
    out: List[List[int]] = []
    for cp in sorted(set(codepoints)):
        if out and cp == out[-1][1] + 1:
            out[-1][1] = cp
        else:
            out.append([cp, cp])
    return [(a, b) for a, b in out]


def encode_intervals(intervals: Sequence[Tuple[int, int]]) -> str:
    parts: List[str] = []
    for a, b in intervals:
        if a == b:
            parts.append(f"{a:X}")
        else:
            parts.append(f"{a:X}..{b:X}")
    return ",".join(parts)


def decode_ranges(encoded: str) -> Set[int]:
    """Decode a dg.font-cmaps/1 range string into a set of codepoints."""
    if not isinstance(encoded, str):
        raise CoverageProblem(f"cmap range encoding must be a string, got {type(encoded).__name__}")
    cps: Set[int] = set()
    if encoded == "":
        return cps
    prev_end = -1
    for token in encoded.split(","):
        if not token:
            raise CoverageProblem("empty token in cmap range string")
        if ".." in token:
            a_text, sep, b_text = token.partition("..")
            if ".." in b_text:
                raise CoverageProblem(f"malformed cmap range {token!r}")
            try:
                a = int(a_text, 16)
                b = int(b_text, 16)
            except ValueError as exc:
                raise CoverageProblem(f"malformed hex in cmap range {token!r}") from exc
        else:
            try:
                a = int(token, 16)
            except ValueError as exc:
                raise CoverageProblem(f"malformed hex in cmap range {token!r}") from exc
            b = a
        if a < 0 or b < a or b > 0x10FFFF:
            raise CoverageProblem(f"invalid cmap range bounds {token!r}")
        if a <= prev_end:
            raise CoverageProblem(
                f"cmap ranges are not sorted/disjoint at {token!r} (previous end U+{prev_end:04X})"
            )
        prev_end = b
        cps.update(range(a, b + 1))
    return cps


def parse_fonts_audit_ranges(tokens: Sequence[str], where: str) -> Set[int]:
    """Parse e07 fonts_audit.json ``cmap.ranges`` entries (``U+XXXX[..U+YYYY]``)."""
    cps: Set[int] = set()
    for token in tokens:
        if not isinstance(token, str):
            raise CoverageProblem(f"{where}: cmap range entry must be a string")
        text = token.strip()
        if ".." in text:
            a_text, _, b_text = text.partition("..")
            if ".." in b_text:
                raise CoverageProblem(f"{where}: malformed range {token!r}")
        else:
            a_text, b_text = text, text
        if not a_text.upper().startswith("U+"):
            raise CoverageProblem(f"{where}: malformed range {token!r} (missing U+ prefix)")
        try:
            a = int(a_text[2:], 16)
            b = int(b_text[2:] if b_text.upper().startswith("U+") else b_text, 16)
        except ValueError as exc:
            raise CoverageProblem(f"{where}: malformed range {token!r}") from exc
        if a < 0 or b < a or b > 0x10FFFF:
            raise CoverageProblem(f"{where}: range bounds out of range {token!r}")
        cps.update(range(a, b + 1))
    return cps


# ---------------------------------------------------------------------------
# Manifest loading / generation
# ---------------------------------------------------------------------------


def _read_json(path: Path, label: str) -> Tuple[Any, bytes]:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CoverageProblem(f"cannot read {label} {path}: {exc}") from exc
    try:
        obj = loc_compile.parse_json_strict(data, str(path))
    except loc_compile.CompileProblem as exc:
        raise CoverageProblem(str(exc)) from exc
    return obj, data


def load_font_manifest(path: Path) -> Dict[str, Any]:
    obj, _ = _read_json(path, "font manifest")
    if not isinstance(obj, dict):
        raise CoverageProblem(f"{path}: font manifest must be a JSON object")
    for field in ("faces", "stacks", "languages"):
        if field not in obj:
            raise CoverageProblem(f"{path}: font manifest missing {field!r}")
    if not isinstance(obj["faces"], dict) or not isinstance(obj["stacks"], dict):
        raise CoverageProblem(f"{path}: font manifest 'faces'/'stacks' must be objects")
    if not isinstance(obj["languages"], list):
        raise CoverageProblem(f"{path}: font manifest 'languages' must be an array")
    return obj


def build_cmap_manifest(
    font_manifest: Dict[str, Any],
    fonts_audit_obj: Any,
    fonts_audit_bytes: bytes,
    fonts_audit_name: str = "fonts_audit.json",
    font_manifest_bytes: Optional[bytes] = None,
    font_manifest_name: str = "font_manifest.json",
) -> Dict[str, Any]:
    if not isinstance(fonts_audit_obj, dict) or not isinstance(fonts_audit_obj.get("fonts"), list):
        raise CoverageProblem("fonts_audit: expected object with a 'fonts' array")
    by_stem: Dict[str, List[Dict[str, Any]]] = {}
    for font in fonts_audit_obj["fonts"]:
        if not isinstance(font, dict) or not isinstance(font.get("file_name"), str):
            raise CoverageProblem("fonts_audit: malformed font entry")
        stem = font["file_name"].rsplit(".", 1)[0]
        by_stem.setdefault(stem, []).append(font)

    faces_out: Dict[str, Any] = {}
    for face_id in sorted(font_manifest["faces"]):
        info = font_manifest["faces"][face_id]
        if not isinstance(info, dict):
            raise CoverageProblem(f"font manifest face {face_id!r} must be an object")
        stem = info.get("stem")
        sha = info.get("sha256")
        if not isinstance(stem, str) or not isinstance(sha, str):
            raise CoverageProblem(f"font manifest face {face_id!r} lacks stem/sha256")
        matches = []
        for font in by_stem.get(stem, []):
            font_sha = font.get("sha256")
            if isinstance(font_sha, dict):
                font_sha = font_sha.get("font_data")
            if font_sha == sha:
                matches.append(font)
        if len(matches) != 1:
            raise CoverageProblem(
                f"fonts_audit: expected exactly one font matching face {face_id!r} "
                f"(stem={stem!r}, sha256={sha!r}), found {len(matches)}"
            )
        font = matches[0]
        cmap = font.get("cmap")
        if not isinstance(cmap, dict) or not isinstance(cmap.get("ranges"), list):
            raise CoverageProblem(f"fonts_audit: font {font.get('file_name')!r} lacks cmap.ranges")
        cps = parse_fonts_audit_ranges(
            cmap["ranges"], f"fonts_audit[{font.get('file_name')}]"
        )
        declared_count = cmap.get("codepoint_count")
        if declared_count is not None and declared_count != len(cps):
            raise CoverageProblem(
                f"fonts_audit: font {font.get('file_name')!r} cmap.codepoint_count "
                f"({declared_count}) != expanded ranges ({len(cps)})"
            )
        manifest_count = info.get("cmap_codepoints")
        if manifest_count is not None and manifest_count != len(cps):
            raise CoverageProblem(
                f"font manifest face {face_id!r} cmap_codepoints ({manifest_count}) "
                f"!= fonts_audit ranges ({len(cps)})"
            )
        faces_out[face_id] = {
            "stem": stem,
            "sha256": sha,
            "codepoint_count": len(cps),
            "ranges": encode_intervals(merge_intervals(cps)),
        }

    manifest: Dict[str, Any] = {
        "schema": CMAP_SCHEMA,
        "generator": {"path": "tools/text/loc_coverage.py", "version": GENERATOR_VERSION},
        "source": {
            "kind": "e07/fonts_audit.json",
            "name": fonts_audit_name,
            "bytes": len(fonts_audit_bytes),
            "sha256": hashlib.sha256(fonts_audit_bytes).hexdigest(),
            "fonts_audited": len(fonts_audit_obj["fonts"]),
            "faces_selected": len(faces_out),
        },
        "encoding": CMAP_ENCODING,
        "faces": faces_out,
    }
    if font_manifest_bytes is not None:
        manifest["font_manifest"] = {
            "name": font_manifest_name,
            "bytes": len(font_manifest_bytes),
            "sha256": hashlib.sha256(font_manifest_bytes).hexdigest(),
        }
    return manifest


def load_cmap_manifest(path: Path) -> Dict[str, Set[int]]:
    obj, _ = _read_json(path, "cmap manifest")
    if not isinstance(obj, dict):
        raise CoverageProblem(f"{path}: cmap manifest must be a JSON object")
    if obj.get("schema") != CMAP_SCHEMA:
        raise CoverageProblem(f"{path}: expected schema {CMAP_SCHEMA!r}, got {obj.get('schema')!r}")
    if obj.get("encoding") != CMAP_ENCODING:
        raise CoverageProblem(f"{path}: unsupported cmap range encoding")
    faces = obj.get("faces")
    if not isinstance(faces, dict):
        raise CoverageProblem(f"{path}: cmap manifest missing 'faces' object")
    result: Dict[str, Set[int]] = {}
    for face_id, info in faces.items():
        if not isinstance(info, dict) or not isinstance(info.get("ranges"), str):
            raise CoverageProblem(f"{path}: malformed face {face_id!r}")
        cps = decode_ranges(info["ranges"])
        count = info.get("codepoint_count")
        if count is not None and count != len(cps):
            raise CoverageProblem(
                f"{path}: face {face_id!r} codepoint_count {count} != decoded ranges {len(cps)}"
            )
        result[face_id] = cps
    return result


def validate_cmap_against_font_manifest(
    cmap_faces: Dict[str, Set[int]], font_manifest: Dict[str, Any]
) -> None:
    for face_id, info in font_manifest["faces"].items():
        if face_id not in cmap_faces:
            raise CoverageProblem(f"cmap manifest missing font manifest face {face_id!r}")
        info = info if isinstance(info, dict) else {}
        declared = info.get("cmap_codepoints")
        if isinstance(declared, int) and declared != len(cmap_faces[face_id]):
            raise CoverageProblem(
                f"cmap coverage for face {face_id!r} has {len(cmap_faces[face_id])} codepoints, "
                f"font manifest declares {declared}"
            )


# ---------------------------------------------------------------------------
# Coverage analysis
# ---------------------------------------------------------------------------


def _stack_faces(font_manifest: Dict[str, Any], role: str, stack_key: str) -> List[str]:
    stacks = font_manifest.get("stacks", {})
    if role not in stacks:
        raise CoverageProblem(f"font manifest has no stack role {role!r}")
    role_stacks = stacks[role]
    if not isinstance(role_stacks, dict) or stack_key not in role_stacks:
        raise CoverageProblem(
            f"font manifest role {role!r} has no stack for key {stack_key!r}"
        )
    entries = role_stacks[stack_key]
    if not isinstance(entries, list):
        raise CoverageProblem(f"font manifest stack {role}/{stack_key} must be an array")
    faces: List[str] = []
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get("face"), str):
            raise CoverageProblem(f"font manifest stack {role}/{stack_key} has malformed entry")
        faces.append(item["face"])
    if not faces:
        raise CoverageProblem(f"font manifest stack {role}/{stack_key} is empty")
    return faces


def analyze_coverage(
    table: loc_compile.LocTableData,
    font_manifest: Dict[str, Any],
    cmap_faces: Dict[str, Set[int]],
    roles: Optional[Sequence[str]] = None,
    languages: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    validate_cmap_against_font_manifest(cmap_faces, font_manifest)
    stacks = font_manifest["stacks"]
    selected_roles = list(roles) if roles else sorted(stacks.keys())
    for role in selected_roles:
        if role not in stacks:
            raise CoverageProblem(f"font manifest has no stack role {role!r}")

    lang_entries = font_manifest["languages"]
    by_table_code: Dict[str, Dict[str, Any]] = {}
    for entry in lang_entries:
        if not isinstance(entry, dict):
            continue
        code = entry.get("table_code")
        if isinstance(code, str):
            by_table_code[code.lower()] = entry

    table_langs = table.languages()
    requested_langs = list(languages) if languages else table_langs
    unknown_filter = [lang for lang in requested_langs if lang not in table_langs]
    if unknown_filter:
        raise CoverageProblem(f"requested languages not present in table: {unknown_filter!r}")

    controls_seen: Set[int] = set()
    results: Dict[str, Any] = {}
    totals: Dict[str, Any] = {
        "languages": len(requested_langs),
        "roles": len(selected_roles),
        "checks": 0,
        "codepoints_checked": 0,
        "missing_codepoints": 0,
        "unmapped_languages": [],
        "ok": True,
    }
    for lang in requested_langs:
        required: Set[int] = set()
        for translations in table.entries.values():
            text = translations.get(lang)
            if text is None:
                continue
            for ch in text:
                cp = ord(ch)
                if _is_control_cp(cp):
                    controls_seen.add(cp)
                else:
                    required.add(cp)

        entry = by_table_code.get(lang.lower())
        if entry is None:
            totals["unmapped_languages"].append(lang)
            totals["ok"] = False
            results[lang] = {
                "mapped": False,
                "required_codepoints": len(required),
                "roles": {},
            }
            continue

        stack_key = entry.get("stack_key")
        language_result: Dict[str, Any] = {
            "mapped": True,
            "culture_id": entry.get("id"),
            "table_code": entry.get("table_code"),
            "stack_key": stack_key,
            "required_codepoints": len(required),
            "roles": {},
        }
        for role in selected_roles:
            face_ids = _stack_faces(font_manifest, role, stack_key)
            already: Set[int] = set()
            faces_used: List[Dict[str, Any]] = []
            for face_id in face_ids:
                if face_id not in cmap_faces:
                    raise CoverageProblem(f"cmap data missing stack face {face_id!r}")
                face_cps = cmap_faces[face_id]
                new_cps = required & face_cps - already
                if new_cps:
                    faces_used.append({"face": face_id, "codepoints": len(new_cps)})
                    already |= new_cps
                if len(already) == len(required):
                    break
            missing = sorted(required - already)
            totals["checks"] += 1
            totals["codepoints_checked"] += len(required)
            totals["missing_codepoints"] += len(missing)
            role_result = {
                "stack_key": stack_key,
                "stack_faces": face_ids,
                "required_codepoints": len(required),
                "covered_codepoints": len(required) - len(missing),
                "missing_codepoints": len(missing),
                "missing": [f"U+{cp:04X}" for cp in missing],
                "faces_used": faces_used,
                "ok": not missing,
            }
            language_result["roles"][role] = role_result
        results[lang] = language_result

    if totals["missing_codepoints"] or totals["unmapped_languages"]:
        totals["ok"] = False
    return {
        "schema": COVERAGE_SCHEMA,
        "generator": {"path": "tools/text/loc_coverage.py", "version": GENERATOR_VERSION},
        "table": {
            "keys": len(table.entries),
            "languages": table_langs,
            "values": sum(len(v) for v in table.entries.values()),
            "controls_skipped": [f"U+{cp:04X}" for cp in sorted(controls_seen)],
        },
        "font_manifest": {
            "faces": len(font_manifest["faces"]),
            "roles": sorted(stacks.keys()),
            "languages": len(font_manifest["languages"]),
        },
        "results": results,
        "totals": totals,
    }


def _load_cmap_source(
    font_manifest: Dict[str, Any],
    font_manifest_bytes: bytes,
    font_manifest_path: Path,
    cmap_manifest_path: Optional[Path],
    fonts_audit_path: Optional[Path],
) -> Tuple[Dict[str, Set[int]], Optional[Dict[str, Any]]]:
    if cmap_manifest_path is not None:
        cmap_faces = load_cmap_manifest(cmap_manifest_path)
        return cmap_faces, None
    if fonts_audit_path is None:
        raise CoverageProblem("one of --cmap-manifest or --fonts-audit is required")
    audit_obj, audit_bytes = _read_json(fonts_audit_path, "fonts audit")
    manifest = build_cmap_manifest(
        font_manifest,
        audit_obj,
        audit_bytes,
        fonts_audit_name=fonts_audit_path.name,
        font_manifest_bytes=font_manifest_bytes,
        font_manifest_name=font_manifest_path.name,
    )
    cmap_faces: Dict[str, Set[int]] = {}
    for face_id, info in manifest["faces"].items():
        cmap_faces[face_id] = decode_ranges(info["ranges"])
    return cmap_faces, manifest


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check localization glyph coverage against font stacks/cmaps")
    parser.add_argument("--font-manifest", required=True, help="x03 data/ui/font_manifest.json")
    parser.add_argument("--cmap-manifest", default="", help="committed dg.font-cmaps/1 JSON")
    parser.add_argument("--fonts-audit", default="", help="e07 fonts_audit.json (derive cmaps on the fly)")
    parser.add_argument("--table", default="", help="canonical or compact dg-loc JSON to check")
    parser.add_argument("--report-out", default="", help="write dg.loc-coverage/1 JSON here")
    parser.add_argument("--language", action="append", default=[], help="limit to a language (repeatable)")
    parser.add_argument("--role", action="append", default=[], help="limit to a role stack (repeatable)")
    parser.add_argument(
        "--generate-cmap",
        default="",
        metavar="OUT",
        help="generate dg.font-cmaps/1 from --fonts-audit + --font-manifest and exit",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="exit 0 even when coverage gaps/unmapped languages are found",
    )
    args = parser.parse_args(argv)

    try:
        font_manifest_path = Path(args.font_manifest)
        font_manifest = load_font_manifest(font_manifest_path)
        font_manifest_bytes = font_manifest_path.read_bytes()
        cmap_manifest_path = Path(args.cmap_manifest) if args.cmap_manifest else None
        fonts_audit_path = Path(args.fonts_audit) if args.fonts_audit else None

        if args.generate_cmap:
            if fonts_audit_path is None:
                raise CoverageProblem("--generate-cmap requires --fonts-audit")
            audit_obj, audit_bytes = _read_json(fonts_audit_path, "fonts audit")
            manifest = build_cmap_manifest(
                font_manifest,
                audit_obj,
                audit_bytes,
                fonts_audit_name=fonts_audit_path.name,
                font_manifest_bytes=font_manifest_bytes,
                font_manifest_name=font_manifest_path.name,
            )
            _write_json(Path(args.generate_cmap), manifest)
            print(
                "wrote {}: {} faces, {} bytes".format(
                    args.generate_cmap,
                    len(manifest["faces"]),
                    Path(args.generate_cmap).stat().st_size,
                )
            )
            return 0

        if not args.table:
            raise CoverageProblem("--table is required (or use --generate-cmap)")

        try:
            table, table_format = loc_compile.load_table_file(Path(args.table))
        except loc_compile.CompileProblem as exc:
            raise CoverageProblem(str(exc)) from exc
        cmap_faces, _ = _load_cmap_source(
            font_manifest,
            font_manifest_bytes,
            font_manifest_path,
            cmap_manifest_path,
            fonts_audit_path,
        )
        report = analyze_coverage(
            table,
            font_manifest,
            cmap_faces,
            roles=args.role or None,
            languages=args.language or None,
        )
        report["table"]["format"] = table_format
        report["table"]["source"] = {
            "name": Path(args.table).name,
            "sha256": hashlib.sha256(Path(args.table).read_bytes()).hexdigest(),
        }
        if cmap_manifest_path is not None:
            report["cmap_source"] = {
                "kind": "cmap-manifest",
                "name": cmap_manifest_path.name,
                "sha256": hashlib.sha256(cmap_manifest_path.read_bytes()).hexdigest(),
            }
        elif fonts_audit_path is not None:
            report["cmap_source"] = {
                "kind": "fonts-audit",
                "name": fonts_audit_path.name,
                "sha256": hashlib.sha256(fonts_audit_path.read_bytes()).hexdigest(),
            }
        if args.report_out:
            _write_json(Path(args.report_out), report)

        totals = report["totals"]
        for lang in report["results"]:
            res = report["results"][lang]
            if not res.get("mapped", True):
                print(f"{lang}: UNMAPPED language in font manifest")
                continue
            parts = []
            for role in res["roles"]:
                rr = res["roles"][role]
                parts.append(
                    "{role} {covered}/{required} missing={missing}".format(
                        role=role,
                        covered=rr["covered_codepoints"],
                        required=rr["required_codepoints"],
                        missing=rr["missing_codepoints"],
                    )
                )
            print(f"{lang}: " + ", ".join(parts))
        print(
            "coverage: languages={languages} checks={checks} missing={missing_codepoints} "
            "unmapped={unmapped} ok={ok}".format(
                languages=totals["languages"],
                checks=totals["checks"],
                missing_codepoints=totals["missing_codepoints"],
                unmapped=len(totals["unmapped_languages"]),
                ok=totals["ok"],
            )
        )
        if totals["ok"] or args.allow_missing:
            return 0
        return 1
    except CoverageProblem as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
