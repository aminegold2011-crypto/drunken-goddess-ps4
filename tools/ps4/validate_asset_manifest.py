#!/usr/bin/env python3
"""Validate a Drunken Goddess Reflux runtime asset manifest (dg.asset-manifest/1).

Usage:
  python tools/ps4/validate_asset_manifest.py docs/ps4/examples/asset_manifest.example.json
  python tools/ps4/validate_asset_manifest.py manifest.json --root /path/to/assets --verify-payloads
  python tools/ps4/validate_asset_manifest.py manifest.json --schema docs/ps4/asset_manifest.schema.json

Checks performed:
  1. JSON Schema validation. Uses the `jsonschema` package (Draft 2020-12) when it is
     importable and always runs a built-in validator for the schema keywords used by
     docs/ps4/asset_manifest.schema.json, so the tool works with the Python stdlib only.
  2. Semantic validation that JSON Schema cannot express: unique paths, pack references,
     aligned offsets, block tables, size/raw_size consistency, no overlapping entries,
     dependency existence and acyclicity, and FAT32/exFAT-safe lowercase path rules.
  3. Optional on-disk verification with --root: pack size/SHA-256, loose file size,
     entry payload bounds, and with --verify-payloads also zlib inflation and entry SHA-256.

Exit code 0 = valid, 1 = invalid (errors printed one per line).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = REPO_ROOT / "docs" / "ps4" / "asset_manifest.schema.json"

MAX_PACK_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB hard cap
MAX_PATH_LEN = 120
MAX_SEGMENT_LEN = 64
PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
RESERVED_DOS_NAMES = {
    "con", "prn", "aux", "nul",
    *{f"com{i}" for i in range(1, 10)},
    *{f"lpt{i}" for i in range(1, 10)},
}
STREAM_TYPES = {"texture", "audio", "video", "raw"}


class SchemaError(Exception):
    pass


# ---------------------------------------------------------------------------
# Built-in JSON Schema subset validator (covers keywords used by our schema)
# ---------------------------------------------------------------------------
def _resolve_ref(root: dict, ref: str) -> dict:
    if not ref.startswith("#/"):
        raise SchemaError(f"only local $ref supported, got {ref!r}")
    node = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise SchemaError(f"unresolvable $ref {ref!r}")
        node = node[part]
    return node


def _type_ok(value, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    raise SchemaError(f"unsupported schema type {expected!r}")


def _validate_node(value, schema: dict, root: dict, path: str, errors: list[str]) -> None:
    if "$ref" in schema:
        _validate_node(value, _resolve_ref(root, schema["$ref"]), root, path, errors)
        return

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in enum {schema['enum']!r}")

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, t) for t in types):
            errors.append(f"{path}: expected type {schema['type']!r}, got {type(value).__name__}")
            return

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: string longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: string {value!r} does not match pattern {schema['pattern']!r}")
        if schema.get("format") == "date-time":
            try:
                _dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"{path}: invalid RFC 3339 date-time {value!r}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")
        if "multipleOf" in schema:
            step = schema["multipleOf"]
            if isinstance(value, float):
                quotient = value / step
                if abs(quotient - round(quotient)) > 1e-9:
                    errors.append(f"{path}: {value} is not a multiple of {step}")
            elif value % step != 0:
                errors.append(f"{path}: {value} is not a multiple of {step}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: array has fewer than minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: array has more than maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            seen = []
            for item in value:
                if item in seen:
                    errors.append(f"{path}: duplicate array item {item!r}")
                    break
                seen.append(item)
        if "items" in schema:
            for idx, item in enumerate(value):
                _validate_node(item, schema["items"], root, f"{path}[{idx}]", errors)

    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required property {req!r}")
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in value:
                _validate_node(value[key], sub, root, f"{path}.{key}", errors)
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unexpected property {key!r}")
        elif isinstance(schema.get("additionalProperties"), dict):
            for key, val in value.items():
                if key not in props:
                    _validate_node(val, schema["additionalProperties"], root, f"{path}.{key}", errors)

    for sub in schema.get("allOf", []):
        _validate_node(value, sub, root, path, errors)

    if "anyOf" in schema:
        branch_errors = []
        for sub in schema["anyOf"]:
            errs: list[str] = []
            _validate_node(value, sub, root, path, errs)
            if not errs:
                branch_errors = []
                break
            branch_errors = errs
        if branch_errors:
            errors.append(f"{path}: does not match anyOf ({branch_errors[0]})")

    if "not" in schema:
        errs = []
        _validate_node(value, schema["not"], root, path, errs)
        if not errs:
            errors.append(f"{path}: value matches a forbidden 'not' schema")

    if "if" in schema:
        cond_errs: list[str] = []
        _validate_node(value, schema["if"], root, path, cond_errs)
        if not cond_errs:
            if "then" in schema:
                _validate_node(value, schema["then"], root, path, errors)
        elif "else" in schema:
            _validate_node(value, schema["else"], root, path, errors)


def validate_with_builtin(manifest: dict, schema: dict) -> list[str]:
    errors: list[str] = []
    _validate_node(manifest, schema, schema, "$", errors)
    return errors


def validate_with_jsonschema(manifest: dict, schema: dict) -> list[str] | None:
    """Return errors via the optional jsonschema package, or None if unavailable."""
    try:
        import jsonschema  # type: ignore
        from jsonschema import Draft202012Validator  # type: ignore
    except Exception:
        return None
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:  # pragma: no cover - defensive
        return [f"$: schema itself is not valid Draft 2020-12: {exc}"]
    validator = Draft202012Validator(schema)
    out: list[str] = []
    for err in sorted(validator.iter_errors(manifest), key=lambda e: list(e.absolute_path)):
        loc = "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in err.absolute_path)
        out.append(f"jsonschema {loc}: {err.message}")
    return out


# ---------------------------------------------------------------------------
# Semantic validation
# ---------------------------------------------------------------------------
def _path_problem(path: str) -> str | None:
    if len(path) > MAX_PATH_LEN:
        return f"path longer than {MAX_PATH_LEN} chars"
    if not PATH_RE.match(path):
        return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'"
    for seg in path.split("/"):
        if len(seg) > MAX_SEGMENT_LEN:
            return f"path segment {seg!r} longer than {MAX_SEGMENT_LEN} chars"
        if seg.endswith("."):
            return f"path segment {seg!r} ends with '.' (unsafe on FAT32/Windows)"
        stem = seg.split(".", 1)[0]
        if stem in RESERVED_DOS_NAMES:
            return f"path segment {seg!r} uses reserved DOS device name {stem!r}"
    return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(4 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _read_range(fh, offset: int, size: int) -> bytes:
    fh.seek(offset)
    data = fh.read(size)
    if len(data) != size:
        raise ValueError(f"short read at {offset}+{size}: got {len(data)}")
    return data


def validate_semantics(manifest: dict, root: Path | None = None, verify_payloads: bool = False) -> list[str]:
    errors: list[str] = []
    packs = manifest.get("packs", [])
    entries = manifest.get("entries", [])

    packs_by_id: dict[str, dict] = {}
    pack_paths: set[str] = set()
    for i, pack in enumerate(packs):
        pid = pack.get("id")
        if pid in packs_by_id:
            errors.append(f"$.packs[{i}]: duplicate pack id {pid!r}")
        else:
            packs_by_id[pid] = pack
        ppath = pack.get("path", "")
        if ppath in pack_paths:
            errors.append(f"$.packs[{i}]: duplicate pack path {ppath!r}")
        pack_paths.add(ppath)
        prob = _path_problem(ppath)
        if prob:
            errors.append(f"$.packs[{i}].path {ppath!r}: {prob}")
        if pack.get("bytes", 0) > MAX_PACK_BYTES:
            errors.append(f"$.packs[{i}]: {pack.get('bytes')} exceeds 2 GiB pack cap")

    seen_paths: dict[str, int] = {}
    paths_set: set[str] = set()
    for i, entry in enumerate(entries):
        p = entry.get("path")
        loc = f"$.entries[{i}]({p})"
        if p in seen_paths:
            errors.append(f"{loc}: duplicate entry path (also at index {seen_paths[p]})")
        else:
            seen_paths[p] = i
        if isinstance(p, str):
            paths_set.add(p)
            prob = _path_problem(p)
            if prob:
                errors.append(f"{loc}: {prob}")

    # intervals per pack for overlap detection
    intervals: dict[str, list[tuple[int, int, str]]] = {}
    deps_map: dict[str, list[str]] = {}
    entry_by_path = {e.get("path"): e for e in entries}

    for i, entry in enumerate(entries):
        p = entry.get("path")
        loc = f"$.entries[{i}]({p})"
        etype = entry.get("type")
        storage = entry.get("storage")
        codec = entry.get("codec")
        align = entry.get("align")
        size = entry.get("size")
        raw_size = entry.get("raw_size")
        residency = entry.get("residency")

        # deps
        deps = entry.get("deps", [])
        deps_map[p] = deps
        for dep in deps:
            if dep == p:
                errors.append(f"{loc}: depends on itself")
            elif dep not in paths_set:
                errors.append(f"{loc}: dependency {dep!r} is not in entries")

        if align is not None and (align & (align - 1)) != 0:
            errors.append(f"{loc}: align {align} is not a power of two")

        if codec == "none" and size is not None and raw_size is not None and raw_size != size:
            errors.append(f"{loc}: codec=none requires raw_size == size ({raw_size} != {size})")

        if storage == "pack":
            pid = entry.get("pack")
            pack = packs_by_id.get(pid)
            offset = entry.get("offset")
            if pack is None:
                errors.append(f"{loc}: pack {pid!r} is not declared in packs[]")
            else:
                pbytes = pack.get("bytes", 0)
                if isinstance(offset, int) and isinstance(size, int):
                    if offset + size > pbytes:
                        errors.append(f"{loc}: range {offset}+{size} exceeds pack {pid!r} bytes {pbytes}")
                if isinstance(offset, int) and isinstance(align, int) and align > 0:
                    if offset % align != 0:
                        errors.append(f"{loc}: offset {offset} is not aligned to {align}")
                if isinstance(offset, int) and isinstance(size, int):
                    intervals.setdefault(pid, []).append((offset, offset + size, str(p)))

            if residency == "stream":
                if etype not in STREAM_TYPES:
                    errors.append(f"{loc}: residency=stream is not allowed for type {etype!r}")
                if codec != "none":
                    errors.append(f"{loc}: residency=stream requires codec=none")
                if "blocks" in entry:
                    errors.append(f"{loc}: residency=stream must not use blocks")
                if not isinstance(entry.get("chunk_size"), int):
                    errors.append(f"{loc}: residency=stream requires chunk_size")
                if isinstance(align, int) and align < 4096:
                    errors.append(f"{loc}: residency=stream requires page alignment (align >= 4096)")
                if isinstance(offset, int) and offset % 4096 != 0:
                    errors.append(f"{loc}: residency=stream offset {offset} is not 4 KiB aligned")

            blocks = entry.get("blocks")
            if blocks is not None:
                if codec != "zlib":
                    errors.append(f"{loc}: blocks are only valid with codec=zlib")
                if not isinstance(offset, int):
                    errors.append(f"{loc}: blocks require an entry offset")
                else:
                    cursor = offset
                    if blocks and blocks[0].get("offset") != offset:
                        errors.append(f"{loc}: blocks[0].offset {blocks[0].get('offset')} != entry offset {offset}")
                    sum_size = 0
                    sum_raw = 0
                    for bi, blk in enumerate(blocks):
                        bo, bs, br = blk.get("offset"), blk.get("size"), blk.get("raw_size")
                        if not all(isinstance(v, int) for v in (bo, bs, br)):
                            continue
                        if bo != cursor:
                            errors.append(f"{loc}: block {bi} offset {bo} is not contiguous (expected {cursor})")
                        if bo % 16 != 0:
                            errors.append(f"{loc}: block {bi} offset {bo} not 16-byte aligned")
                        if bs >= br:
                            errors.append(f"{loc}: block {bi} compressed size {bs} >= raw size {br}")
                        if pack is not None and bo + bs > pack.get("bytes", 0):
                            errors.append(f"{loc}: block {bi} range exceeds pack {pid!r} size")
                        cursor = bo + bs
                        sum_size += bs
                        sum_raw += br
                    if sum_size != size:
                        errors.append(f"{loc}: sum(block.size) {sum_size} != entry size {size}")
                    if sum_raw != raw_size:
                        errors.append(f"{loc}: sum(block.raw_size) {sum_raw} != entry raw_size {raw_size}")
            elif codec == "zlib":
                if isinstance(size, int) and isinstance(raw_size, int) and size >= raw_size:
                    errors.append(f"{loc}: zlib entry must shrink (size {size} >= raw_size {raw_size})")

        elif storage == "loose":
            if p in pack_paths:
                errors.append(f"{loc}: loose entry path collides with a pack path")
            if codec != "none":
                errors.append(f"{loc}: loose entries must use codec=none")
            for bad in ("pack", "offset", "blocks"):
                if bad in entry:
                    errors.append(f"{loc}: loose entry must not have {bad!r}")

        if entry.get("gpu_direct") is True:
            if etype != "texture":
                errors.append(f"{loc}: gpu_direct is only valid for textures")
            if isinstance(align, int) and align < 256:
                errors.append(f"{loc}: gpu_direct textures need align >= 256")

        # type specific sanity
        meta = entry.get("meta")
        if isinstance(meta, dict):
            if etype == "texture":
                w, h = meta.get("width"), meta.get("height")
                if isinstance(w, int) and isinstance(h, int) and isinstance(meta.get("mip_count"), int):
                    max_mips = 1 + max(w, h).bit_length() - 1
                    if meta["mip_count"] > max_mips:
                        errors.append(f"{loc}: mip_count {meta['mip_count']} exceeds {max_mips} for {w}x{h}")
            if etype == "audio" and meta.get("sample_format") in {"s16le", "f32le"} and codec == "none":
                sr, ch, ms = meta.get("sample_rate"), meta.get("channels"), meta.get("duration_ms")
                bytes_per_sample = 2 if meta["sample_format"] == "s16le" else 4
                if all(isinstance(v, int) for v in (sr, ch, ms)):
                    expected = (sr * ms // 1000) * ch * bytes_per_sample
                    if abs(expected - raw_size) > sr * ch * bytes_per_sample // 10 + 64:
                        errors.append(
                            f"{loc}: raw_size {raw_size} does not match PCM estimate {expected} for {ms} ms"
                        )

    # overlap detection
    for pid, spans in intervals.items():
        spans.sort()
        for (s0, e0, n0), (s1, e1, n1) in zip(spans, spans[1:]):
            if s1 < e0:
                errors.append(f"pack {pid!r}: entries {n0!r} [{s0},{e0}) and {n1!r} [{s1},{e1}) overlap")

    # dependency cycles
    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        stack.append(node)
        for dep in deps_map.get(node, []):
            if dep not in deps_map:
                continue
            if state.get(dep) == 1:
                cycle = " -> ".join(stack[stack.index(dep):] + [dep])
                errors.append(f"dependency cycle: {cycle}")
            elif state.get(dep, 0) == 0:
                visit(dep, stack)
        stack.pop()
        state[node] = 2

    for node in deps_map:
        if state.get(node, 0) == 0:
            visit(node, [])

    # optional on-disk checks
    if root is not None:
        if not root.is_dir():
            errors.append(f"--root {root}: directory does not exist")
            return errors
        for i, pack in enumerate(packs):
            fpath = root / pack["path"]
            if not fpath.is_file():
                errors.append(f"pack {pack['id']!r}: missing file {fpath}")
                continue
            actual = fpath.stat().st_size
            if actual != pack["bytes"]:
                errors.append(f"pack {pack['id']!r}: size {actual} != declared bytes {pack['bytes']}")
                continue
            digest = _sha256_file(fpath)
            if digest != pack["sha256"]:
                errors.append(f"pack {pack['id']!r}: sha256 {digest} != declared {pack['sha256']}")

        if verify_payloads:
            open_packs: dict[str, object] = {}
            try:
                for i, entry in enumerate(entries):
                    p = entry["path"]
                    loc = f"$.entries[{i}]({p})"
                    raw: bytes | None = None
                    if entry["storage"] == "loose":
                        fpath = root / p
                        if not fpath.is_file():
                            errors.append(f"{loc}: missing loose file {fpath}")
                            continue
                        if fpath.stat().st_size != entry["size"]:
                            errors.append(f"{loc}: loose file size {fpath.stat().st_size} != {entry['size']}")
                        raw = fpath.read_bytes()
                    else:
                        pack = packs_by_id[entry["pack"]]
                        fpath = root / pack["path"]
                        if not fpath.is_file():
                            continue
                        fh = open_packs.get(entry["pack"])
                        if fh is None:
                            fh = fpath.open("rb")
                            open_packs[entry["pack"]] = fh
                        try:
                            if "blocks" in entry:
                                parts = []
                                for blk in entry["blocks"]:
                                    parts.append(zlib.decompress(_read_range(fh, blk["offset"], blk["size"])))
                                raw = b"".join(parts)
                                if len(raw) != entry["raw_size"]:
                                    errors.append(f"{loc}: inflated {len(raw)} bytes != raw_size {entry['raw_size']}")
                            else:
                                data = _read_range(fh, entry["offset"], entry["size"])
                                if entry["codec"] == "zlib":
                                    raw = zlib.decompress(data)
                                    if len(raw) != entry["raw_size"]:
                                        errors.append(f"{loc}: inflated {len(raw)} bytes != raw_size {entry['raw_size']}")
                                else:
                                    raw = data
                        except (ValueError, zlib.error) as exc:
                            errors.append(f"{loc}: payload read/decompress failed: {exc}")
                    if raw is not None and "sha256" in entry:
                        digest = hashlib.sha256(raw).hexdigest()
                        if digest != entry["sha256"]:
                            errors.append(f"{loc}: payload sha256 {digest} != declared {entry['sha256']}")
            finally:
                for fh in open_packs.values():
                    fh.close()  # type: ignore[union-attr]

    return errors


def load_and_validate(manifest_path: Path, schema_path: Path = DEFAULT_SCHEMA,
                      root: Path | None = None, verify_payloads: bool = False,
                      use_jsonschema: bool = True) -> tuple[dict, list[str], list[str]]:
    """Return (manifest, schema_errors, semantic_errors)."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema_errors = validate_with_builtin(manifest, schema)
    if use_jsonschema:
        js_errors = validate_with_jsonschema(manifest, schema)
        if js_errors is not None:
            for e in js_errors:
                if e not in schema_errors:
                    schema_errors.append(e)
    semantic_errors = validate_semantics(manifest, root=root, verify_payloads=verify_payloads)
    return manifest, schema_errors, semantic_errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate a dg.asset-manifest/1 JSON manifest")
    ap.add_argument("manifest", help="path to manifest JSON")
    ap.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="path to JSON Schema file")
    ap.add_argument("--root", default="", help="asset root directory for file/sha256 checks")
    ap.add_argument("--verify-payloads", action="store_true",
                    help="with --root: inflate zlib entries and verify payload sha256/bounds")
    ap.add_argument("--no-jsonschema", action="store_true",
                    help="skip the optional jsonschema package cross-check")
    args = ap.parse_args(argv)

    manifest_path = Path(args.manifest)
    try:
        manifest, schema_errors, semantic_errors = load_and_validate(
            manifest_path,
            schema_path=Path(args.schema),
            root=Path(args.root) if args.root else None,
            verify_payloads=args.verify_payloads,
            use_jsonschema=not args.no_jsonschema,
        )
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    errors = schema_errors + semantic_errors
    packs = manifest.get("packs", [])
    entries = manifest.get("entries", [])
    if errors:
        print(f"INVALID {manifest_path}: {len(schema_errors)} schema error(s), {len(semantic_errors)} semantic error(s)")
        for e in errors:
            print(f"  - {e}")
        return 1

    js_state = "skipped" if args.no_jsonschema else (
        "jsonschema+draft2020-12" if validate_with_jsonschema(manifest, json.loads(
            Path(args.schema).read_text(encoding="utf-8"))) is not None else "builtin-only")
    print(
        f"OK {manifest_path}: schema={manifest.get('schema')} packs={len(packs)} "
        f"entries={len(entries)} pack_bytes={sum(p['bytes'] for p in packs)} "
        f"validator={js_state}"
        + (f" root_checked={args.root} payloads={'verified' if args.verify_payloads else 'not-verified'}"
           if args.root else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
