#!/usr/bin/env python3
"""Repair stale stored source-font GUIDs in dynamic TextMeshPro font assets.

Background (agent-25, tam05 slice D1):
  Exported dynamic TMP_FontAsset YAML stores the original project's GUID in
  `m_SourceFontFileGUID` and `m_CreationSettings.sourceFontFileGUID`, while the
  serialized `m_SourceFontFile` object reference and the exported Font `.meta`
  carry the new exported GUID. At runtime (non-editor) TMP loads the font from
  `m_SourceFontFile` (TMP_FontAsset.LoadFontFace, 3.2.0-pre.15 L1173-1204); the
  stored GUID is used by editor-side helpers (TMP_FontAsset.SourceFont_EditorRef,
  TMP_EditorResourceManager.GetSourceFontRef L204-208) and legacy creation
  metadata. Patching the two stored GUID strings makes the asset self-consistent
  for editor reimports without touching any object reference or atlas data.

Safety rules:
  * Only `m_AtlasPopulationMode: 1` (Dynamic) TMP font assets with a resolved
    `m_SourceFontFile` reference to an exported .ttf/.otf are touched.
  * Static fonts (`m_AtlasPopulationMode: 0`, `m_SourceFontFile: {fileID: 0}`)
    are skipped: their stored GUID is upstream TMP legacy metadata.
  * Only the GUID token on the two lines is replaced; BOM, line endings and all
    other bytes are preserved. Files are validated before any write; --apply is
    all-or-nothing across the project and idempotent.

Usage:
  python fix_tmp_font_guids.py --project C:/taming/UnityProject              # dry-run
  python fix_tmp_font_guids.py --project C:/taming/UnityProject --check      # CI check
  python fix_tmp_font_guids.py --project C:/taming/UnityProject --apply
  python fix_tmp_font_guids.py --project C:/taming/UnityProject --json plan.json

Exit codes: 0 success/no pending changes; 1 validation error or --check found
pending changes; 2 bad arguments/project.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

SCHEMA = "taming-tam05-agent25-tmp-font-guid-fix-v1"
FONT_EXTS = (".ttf", ".otf")

POP_RE = re.compile(r"^  m_AtlasPopulationMode:[ \t]*(\d+)[ \t]*$")
SRC_REF_RE = re.compile(
    r"^  m_SourceFontFile:[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}[ \t]*$")
STORED_RE = re.compile(r"^  m_SourceFontFileGUID:[ \t]*(.*)$")
CREATION_RE = re.compile(r"^    sourceFontFileGUID:[ \t]*(.*)$")
META_GUID_RE = re.compile(r"^guid:[ \t]*([0-9a-f]{32})[ \t]*\r?$", re.M)
GUID_TOKEN_RE = re.compile(r"[0-9a-f]{32}")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_text_any(path: str) -> str:
    with open(path, "rb") as f:
        raw = f.read()
    return raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def load_guid_map(assets: str):
    guids = {}
    for dp, dn, fn in os.walk(assets):
        dn.sort()
        for f in sorted(fn):
            if not f.endswith(".meta"):
                continue
            p = os.path.join(dp, f)
            text = read_text_any(p)
            m = META_GUID_RE.search(text)
            if not m:
                continue
            rel = os.path.relpath(p[:-5], assets).replace("\\", "/")
            guids.setdefault(m.group(1), rel)
    return guids


def split_eol(line: str):
    body = line.rstrip("\r\n")
    return body, line[len(body):]


def decode_preserve(raw: bytes):
    bom = b""
    if raw.startswith(b"\xef\xbb\xbf"):
        bom = b"\xef\xbb\xbf"
        raw = raw[3:]
    return bom, raw.decode("utf-8")


def analyze_asset(assets: str, rel: str, guid_map: dict):
    """Return (plan, error_or_None). plan=None when file is skipped (static)."""
    path = os.path.join(assets, rel)
    with open(path, "rb") as f:
        raw = f.read()
    bom, text = decode_preserve(raw)
    lines = text.splitlines(keepends=True)

    pop_idx = None
    for i, line in enumerate(lines):
        b, _ = split_eol(line)
        m = POP_RE.match(b)
        if m:
            if pop_idx is not None:
                return None, {"asset": rel, "error": "multiple m_AtlasPopulationMode lines"}
            pop_idx = i
    if pop_idx is None:
        return None, None  # not a TMP font asset
    pop_mode = int(POP_RE.match(split_eol(lines[pop_idx])[0]).group(1))
    if pop_mode != 1:
        return {"asset": rel, "skipped": "static_or_non_dynamic", "atlas_population_mode": pop_mode}, None

    src_idx = None
    src_guid = None
    src_fileid = None
    for i, line in enumerate(lines):
        b, _ = split_eol(line)
        m = SRC_REF_RE.match(b)
        if m:
            if src_idx is not None:
                return None, {"asset": rel, "error": "multiple m_SourceFontFile lines"}
            src_idx = i
            src_fileid = int(m.group(1))
            src_guid = m.group(2)
    if src_idx is None or src_fileid == 0:
        return None, {"asset": rel, "error": "dynamic TMP font has no serialized m_SourceFontFile reference"}
    target = guid_map.get(src_guid)
    if target is None:
        return None, {"asset": rel, "error": f"m_SourceFontFile guid {src_guid} does not resolve to an exported asset"}
    if not target.lower().endswith(FONT_EXTS) or not os.path.isfile(os.path.join(assets, target)):
        return None, {"asset": rel, "error": f"m_SourceFontFile guid {src_guid} resolves to non-font {target}"}

    stored_idxs = []
    creation_idxs = []
    for i, line in enumerate(lines):
        b, _ = split_eol(line)
        if STORED_RE.match(b):
            stored_idxs.append(i)
        if CREATION_RE.match(b):
            creation_idxs.append(i)
    if len(stored_idxs) != 1:
        return None, {"asset": rel, "error": f"expected exactly 1 m_SourceFontFileGUID line, found {len(stored_idxs)}"}
    if len(creation_idxs) != 1:
        return None, {"asset": rel, "error": f"expected exactly 1 m_CreationSettings.sourceFontFileGUID line, found {len(creation_idxs)}"}

    edits = []
    new_lines = list(lines)
    for i, field, cre in ((stored_idxs[0], "m_SourceFontFileGUID", STORED_RE),
                          (creation_idxs[0], "m_CreationSettings.sourceFontFileGUID", CREATION_RE)):
        body, eol = split_eol(lines[i])
        m = cre.match(body)
        old_val = m.group(1).strip()
        if old_val == src_guid:
            continue
        if old_val != "" and not GUID_TOKEN_RE.fullmatch(old_val):
            return None, {"asset": rel, "error": f"{field} has unsupported value {old_val!r}"}
        new_body = body[:m.start(1)] + src_guid + body[m.end(1):]
        new_lines[i] = new_body + eol
        edits.append({"line": i + 1, "field": field, "old": old_val, "new": src_guid})

    new_text = "".join(new_lines)
    new_raw = bom + new_text.encode("utf-8")
    return {
        "asset": rel,
        "source_font_target": target,
        "source_font_guid": src_guid,
        "changed": bool(edits),
        "edits": edits,
        "sha256_before": sha256_bytes(raw),
        "sha256_after": sha256_bytes(new_raw),
        "bytes_before": len(raw),
        "bytes_after": len(new_raw),
        "_new_raw": new_raw,
    }, None


def strip_line_numbers(diff_line: str) -> str:
    return diff_line


def run(project: str, apply: bool, check: bool):
    assets = os.path.join(project, "Assets")
    if not os.path.isdir(assets):
        raise SystemExit(f"ERROR: Assets directory not found under {project}")
    guid_map = load_guid_map(assets)
    candidates = []
    for dp, dn, fn in os.walk(assets):
        dn.sort()
        for f in sorted(fn):
            if f.lower().endswith(".asset"):
                candidates.append(os.path.relpath(os.path.join(dp, f), assets).replace("\\", "/"))
    candidates.sort()

    plans, skipped, errors = [], [], []
    for rel in candidates:
        plan, err = analyze_asset(assets, rel, guid_map)
        if err:
            errors.append(err)
        elif plan is None:
            continue
        elif plan.get("skipped"):
            skipped.append(plan)
        else:
            plans.append(plan)

    changed = [p for p in plans if p["changed"]]
    result = {
        "schema": SCHEMA,
        "mode": "apply" if apply else ("check" if check else "dry-run"),
        "summary": {
            "dynamic_tmp_fonts": len(plans),
            "already_consistent": len(plans) - len(changed),
            "pending_changes": len(changed),
            "skipped_static_or_other": len(skipped),
            "errors": len(errors),
        },
        "files": sorted(plans, key=lambda p: p["asset"]),
        "skipped": skipped,
        "errors": errors,
    }
    if errors:
        for e in errors:
            print(f"ERROR {e['asset']}: {e['error']}", file=sys.stderr)
        return result, 1, list(result["files"])
    if check:
        return result, (1 if changed else 0), list(result["files"])
    if not apply or not changed:
        return result, 0, list(result["files"])

    # All files validated: write atomically (temp + replace) all changed assets.
    for p in changed:
        dst = os.path.join(assets, p["asset"])
        tmp = dst + ".agent25_tmp"
        with open(tmp, "wb") as f:
            f.write(p["_new_raw"])
        os.replace(tmp, dst)
        with open(dst, "rb") as f:
            back = f.read()
        if sha256_bytes(back) != p["sha256_after"]:
            return result, 1, list(result["files"])
        # idempotency self-check
        plan2, err2 = analyze_asset(assets, p["asset"], guid_map)
        if err2 or plan2 is None or plan2.get("changed"):
            return result, 1, list(result["files"])
    return result, 0, list(result["files"])


def public_result(r):
    out = dict(r)
    out["files"] = [{k: v for k, v in p.items() if not k.startswith("_")} for p in r["files"]]
    return out


def print_diff(plans):
    for p in plans:
        if not p["changed"]:
            continue
        print(f"--- a/Assets/{p['asset']}")
        print(f"+++ b/Assets/{p['asset']}")
        for e in p["edits"]:
            print(f"@@ line {e['line']} ({e['field']}) @@")
            print(f"- {e['field']}: {e['old']}")
            print(f"+ {e['field']}: {e['new']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=r"C:\taming\UnityProject", help="Unity project root containing Assets/")
    ap.add_argument("--apply", action="store_true", help="Write changes (default is dry-run)")
    ap.add_argument("--check", action="store_true", help="No writes; exit 1 if changes are pending")
    ap.add_argument("--json", dest="json_out", help="Write JSON plan/result to this path")
    ap.add_argument("--quiet", action="store_true", help="Only print diff/errors, no summary line")
    args = ap.parse_args(argv)
    if args.apply and args.check:
        print("ERROR: --apply and --check are mutually exclusive", file=sys.stderr)
        return 2
    if not os.path.isdir(args.project):
        print(f"ERROR: project not found: {args.project}", file=sys.stderr)
        return 2
    result, rc, plans = run(args.project, args.apply, args.check)
    if not args.quiet:
        s = result["summary"]
        print(f"dynamic_tmp_fonts={s['dynamic_tmp_fonts']} already_consistent={s['already_consistent']} "
              f"pending_changes={s['pending_changes']} skipped_static_or_other={s['skipped_static_or_other']} "
              f"errors={s['errors']}")
    print_diff(plans)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(public_result(result), indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
