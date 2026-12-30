#!/usr/bin/env python3
"""Apply the Taming repair overlay (tam01-tam05 fixes) to a prepared UnityProject.

Usage:
  apply_taming_overlay.py <overlay-dir> <UnityProject-dir> [--manifest out.json]
                          [--min-files N] [--dry-run]

The overlay directory mirrors the UnityProject layout. The only top-level
directories copied are Assets/, Packages/ and ProjectSettings/; root-level
README.md / manifest.json / deletions.json files are ignored so the overlay can
live as a normal directory in the public CI repository. Every file is hashed,
copied, and re-read to verify the target bytes. Binary extensions and
NUL-containing files are rejected (deliver text fixes only; never commit
original game binaries).

Optional root-level `deletions.json` ("delete": ["Assets/...", ...]) lists
project-relative paths that the copy-only overlay must remove (for example the
superseded AssetRipper stub .shader/.shader.meta files replaced by tam05
.shadergraph assets that reuse the same GUIDs). Missing paths are recorded as
"already_missing" so re-runs are idempotent.

Exit codes: 0 = overlay applied (and >= min-files copied), 1 = validation or
IO error, 2 = usage error.
"""
import argparse
import hashlib
import json
import os
import sys

ALLOWED_TOP = ("Assets", "Packages", "ProjectSettings")
IGNORED_ROOT_FILES = {"README.md", "manifest.json", "deletions.json"}
DELETIONS_FILE = "deletions.json"
FORBIDDEN_EXTENSIONS = {
    ".dll", ".exe", ".so", ".dylib", ".a", ".lib", ".pdb", ".zip", ".ipa",
    ".7z", ".gz", ".tar", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tga",
    ".psd", ".exr", ".mp3", ".wav", ".ogg", ".wem", ".bnk", ".mp4", ".mov",
    ".webm", ".ttf", ".otf", ".woff", ".woff2", ".fbx", ".obj", ".blend",
    ".pak", ".ucas", ".utoc", ".aseprite",
}


class OverlayError(RuntimeError):
    pass


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def collect_overlay(overlay):
    if not os.path.isdir(overlay):
        raise OverlayError("overlay directory not found: " + overlay)
    overlay = os.path.abspath(overlay)
    entries = []
    for top in sorted(os.listdir(overlay)):
        full = os.path.join(overlay, top)
        if os.path.islink(full):
            raise OverlayError("symlink not allowed in overlay: " + top)
        if top in IGNORED_ROOT_FILES and os.path.isfile(full):
            continue
        if top not in ALLOWED_TOP:
            raise OverlayError(
                "unexpected top-level overlay entry %r (allowed directories: %s; ignored root files: %s)"
                % (top, ", ".join(ALLOWED_TOP), ", ".join(sorted(IGNORED_ROOT_FILES)))
            )
        if not os.path.isdir(full):
            raise OverlayError("overlay top-level entry is not a directory: " + top)
        for root, dirs, files in os.walk(full):
            dirs.sort()
            for name in dirs:
                if os.path.islink(os.path.join(root, name)):
                    raise OverlayError("symlink not allowed in overlay: " + os.path.relpath(os.path.join(root, name), overlay))
            for name in sorted(files):
                src = os.path.join(root, name)
                if os.path.islink(src):
                    raise OverlayError("symlink not allowed in overlay: " + os.path.relpath(src, overlay))
                rel = os.path.relpath(src, overlay).replace(os.sep, "/")
                parts = rel.split("/")
                if any(p in ("", ".", "..") for p in parts):
                    raise OverlayError("unsafe overlay path: " + rel)
                lower = name.lower()
                for ext in FORBIDDEN_EXTENSIONS:
                    if lower.endswith(ext):
                        raise OverlayError("binary/asset file not allowed in overlay: " + rel)
                with open(src, "rb") as handle:
                    data = handle.read()
                if b"\x00" in data[:8192]:
                    raise OverlayError("binary file (NUL bytes) not allowed in overlay: " + rel)
                entries.append((rel, src, data))
    return overlay, entries


def load_deletions(overlay):
    """Read optional <overlay>/deletions.json -> validated relative paths."""
    path = os.path.join(overlay, DELETIONS_FILE)
    if not os.path.exists(path):
        return []
    if os.path.islink(path) or not os.path.isfile(path):
        raise OverlayError("deletions.json must be a regular file (no symlink)")
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except Exception as exc:
        raise OverlayError("deletions.json is not valid JSON: %s" % exc)
    if isinstance(doc, dict):
        items = doc.get("delete", [])
    elif isinstance(doc, list):
        items = doc
    else:
        raise OverlayError("deletions.json must be a JSON object with a 'delete' list")
    if not isinstance(items, list):
        raise OverlayError("deletions.json 'delete' must be a list of relative paths")
    out = []
    seen = set()
    for item in items:
        if not isinstance(item, str) or not item:
            raise OverlayError("deletions.json entry must be a non-empty string: %r" % (item,))
        rel = item.replace("\\", "/")
        if rel.startswith("/") or ":" in rel:
            raise OverlayError("unsafe deletion path: " + rel)
        parts = rel.split("/")
        if any(p in ("", ".", "..") for p in parts):
            raise OverlayError("unsafe deletion path: " + rel)
        if parts[0] not in ALLOWED_TOP:
            raise OverlayError("deletion path outside allowed top-level dirs: " + rel)
        if rel in seen:
            continue
        seen.add(rel)
        out.append(rel)
    return out


def apply_overlay(overlay, project, manifest=None, min_files=1, dry_run=False):
    overlay_abs, entries = collect_overlay(overlay)
    deletions = load_deletions(overlay_abs)
    if len(entries) < min_files:
        raise OverlayError(
            "overlay has %d file(s), need at least %d; add the tam01-tam05 text fixes under %s/"
            % (len(entries), min_files, overlay_abs)
        )
    if not os.path.isdir(project):
        raise OverlayError("UnityProject directory not found: " + project)
    project = os.path.abspath(project)
    deleted = []
    for rel in deletions:
        dst = os.path.join(project, *rel.split("/"))
        if os.path.islink(dst) or os.path.isdir(dst):
            raise OverlayError("refusing to delete directory/symlink listed in deletions.json: " + rel)
        if os.path.exists(dst):
            with open(dst, "rb") as handle:
                before = handle.read()
            entry = {
                "path": rel,
                "action": "delete",
                "bytes": len(before),
                "before_sha256": sha256_bytes(before),
            }
            if not dry_run:
                os.remove(dst)
            deleted.append(entry)
        else:
            deleted.append({"path": rel, "action": "already_missing"})
    applied = []
    for rel, src, data in entries:
        dst = os.path.join(project, *rel.split("/"))
        action = "replace" if os.path.exists(dst) else "add"
        digest = sha256_bytes(data)
        if not dry_run:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            # Write atomically enough for CI: temp file + replace after verifying bytes.
            tmp = dst + ".overlay-tmp"
            with open(tmp, "wb") as handle:
                handle.write(data)
            with open(tmp, "rb") as handle:
                copied = handle.read()
            if sha256_bytes(copied) != digest:
                os.remove(tmp)
                raise OverlayError("post-copy hash mismatch for " + rel)
            os.replace(tmp, dst)
        applied.append({
            "path": rel,
            "action": action,
            "bytes": len(data),
            "sha256": digest,
            "source": os.path.relpath(src, overlay_abs).replace(os.sep, "/"),
        })
    result = {
        "overlay": os.path.basename(overlay_abs),
        "project": os.path.basename(project),
        "dry_run": bool(dry_run),
        "files": len(applied),
        "total_bytes": sum(item["bytes"] for item in applied),
        "applied": applied,
        "deletions": len(deleted),
        "deleted": deleted,
    }
    manifest_text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if manifest and not dry_run:
        os.makedirs(os.path.dirname(os.path.abspath(manifest)), exist_ok=True)
        with open(manifest, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(manifest_text)
    for entry in deleted:
        if entry["action"] == "delete":
            print("overlay: delete %s (%d bytes, before sha256 %s)" % (entry["path"], entry["bytes"], entry["before_sha256"]))
        else:
            print("overlay: already_missing %s" % entry["path"])
    for item in applied:
        print("overlay: %s %s (%d bytes, sha256 %s)" % (item["action"], item["path"], item["bytes"], item["sha256"]))
    deleted_count = sum(1 for e in deleted if e["action"] == "delete")
    missing_count = len(deleted) - deleted_count
    print(
        "overlay OK: files=%d bytes=%d deletions=%d already_missing=%d dry_run=%s manifest=%s"
        % (len(applied), result["total_bytes"], deleted_count, missing_count, dry_run, manifest or "(not written)")
    )
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("overlay")
    parser.add_argument("project")
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--min-files", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        apply_overlay(
            args.overlay,
            args.project,
            manifest=args.manifest,
            min_files=args.min_files,
            dry_run=args.dry_run,
        )
    except OverlayError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
