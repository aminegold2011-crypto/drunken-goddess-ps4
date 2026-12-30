#!/usr/bin/env python3
"""Apply the Taming repair overlay (tam01-tam05 fixes) to a prepared UnityProject.

Usage:
  apply_taming_overlay.py <overlay-dir> <UnityProject-dir> [--manifest out.json]
                          [--min-files N] [--dry-run]

The overlay directory mirrors the UnityProject layout. The only top-level
directories copied are Assets/, Packages/ and ProjectSettings/; root-level
README.md / manifest.json files are ignored so the overlay can live as a normal
directory in the public CI repository. Every file is hashed, copied, and
re-read to verify the target bytes. Binary extensions and NUL-containing files
are rejected (deliver text fixes only; never commit original game binaries).

An optional root-level `deletions.json` lists project files made obsolete by
the overlay (for example the 3 TMP stub `.shader` files and their `.meta` files
that tam05 replaces with `.shadergraph` assets). Accepted forms are a JSON list
of forward-slash relative paths under Assets/, Packages/ or ProjectSettings/,
or `{"delete": [...]}`. A path may not also be supplied as a copied overlay
file; missing deletion targets are reported as `already_missing` so the step is
idempotent. Deletions are recorded in the overlay manifest.

Exit codes: 0 = overlay applied (and >= min-files copied), 1 = validation or
IO error, 2 = usage error.
"""
import argparse
import hashlib
import json
import os
import sys

ALLOWED_TOP = ("Assets", "Packages", "ProjectSettings")
IGNORED_ROOT_FILES = {"README.md", "manifest.json"}
DELETIONS_FILENAME = "deletions.json"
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
    deletions_path = None
    for top in sorted(os.listdir(overlay)):
        full = os.path.join(overlay, top)
        if os.path.islink(full):
            raise OverlayError("symlink not allowed in overlay: " + top)
        if top == DELETIONS_FILENAME and os.path.isfile(full):
            deletions_path = full
            continue
        if top in IGNORED_ROOT_FILES and os.path.isfile(full):
            continue
        if top not in ALLOWED_TOP:
            raise OverlayError(
                "unexpected top-level overlay entry %r (allowed directories: %s; ignored root files: %s; optional deletion manifest: %s)"
                % (top, ", ".join(ALLOWED_TOP), ", ".join(sorted(IGNORED_ROOT_FILES)), DELETIONS_FILENAME)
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
    return overlay, entries, deletions_path


def load_deletions(deletions_path):
    """Parse and validate an optional deletions.json manifest."""
    if not deletions_path:
        return []
    try:
        with open(deletions_path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OverlayError("invalid deletion manifest %s: %s" % (deletions_path, exc))
    if isinstance(payload, dict):
        extra = sorted(set(payload.keys()) - {"delete"})
        if extra:
            raise OverlayError("deletion manifest has unsupported key(s) %s (only 'delete' is allowed)" % ", ".join(extra))
        raw = payload.get("delete")
    else:
        raw = payload
    if not isinstance(raw, list):
        raise OverlayError("deletion manifest must be a JSON list of paths or {\"delete\": [...]}")
    targets = []
    seen = set()
    for item in raw:
        if not isinstance(item, str) or not item:
            raise OverlayError("invalid deletion entry %r (must be a non-empty string)" % (item,))
        if item != item.strip():
            raise OverlayError("deletion path has surrounding whitespace: %r" % (item,))
        if "\\" in item:
            raise OverlayError("deletion path must use forward slashes: %s" % item)
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in item):
            raise OverlayError("control character in deletion path: %r" % (item,))
        parts = item.split("/")
        if item.startswith("/") or ":" in item or any(p in ("", ".", "..") for p in parts):
            raise OverlayError("unsafe deletion path: %s" % item)
        if parts[0] not in ALLOWED_TOP:
            raise OverlayError("deletion path outside overlay trees (%s): %s" % (", ".join(ALLOWED_TOP), item))
        if item in seen:
            raise OverlayError("duplicate deletion path: %s" % item)
        seen.add(item)
        targets.append(item)
    return targets


def plan_deletions(project, targets):
    project_abs = os.path.abspath(project)
    project_real = os.path.realpath(project_abs)
    actions = []
    for rel in targets:
        dst = os.path.join(project_abs, *rel.split("/"))
        parent_real = os.path.realpath(os.path.dirname(dst))
        if parent_real != project_real and not parent_real.startswith(project_real + os.sep):
            raise OverlayError("deletion path escapes UnityProject: " + rel)
        if os.path.lexists(dst):
            if os.path.islink(dst) or not os.path.isfile(dst):
                raise OverlayError("deletion target is not a regular file: " + rel)
            with open(dst, "rb") as handle:
                data = handle.read()
            actions.append({
                "path": rel,
                "action": "delete",
                "bytes": len(data),
                "sha256": sha256_bytes(data),
            })
        else:
            actions.append({
                "path": rel,
                "action": "already_missing",
                "bytes": 0,
                "sha256": None,
            })
    return actions


def apply_overlay(overlay, project, manifest=None, min_files=1, dry_run=False):
    overlay_abs, entries, deletions_path = collect_overlay(overlay)
    if len(entries) < min_files:
        raise OverlayError(
            "overlay has %d file(s), need at least %d; add the tam01-tam05 text fixes under %s/"
            % (len(entries), min_files, overlay_abs)
        )
    if not os.path.isdir(project):
        raise OverlayError("UnityProject directory not found: " + project)
    project = os.path.abspath(project)
    deletion_targets = load_deletions(deletions_path)
    copied_paths = {rel for rel, _src, _data in entries}
    overlap = sorted(copied_paths & set(deletion_targets))
    if overlap:
        raise OverlayError("path(s) both supplied by overlay and listed in %s: %s" % (DELETIONS_FILENAME, ", ".join(overlap)))
    deletion_actions = plan_deletions(project, deletion_targets)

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

    if not dry_run:
        for item in deletion_actions:
            if item["action"] != "delete":
                continue
            dst = os.path.join(project, *item["path"].split("/"))
            try:
                os.remove(dst)
            except OSError as exc:
                raise OverlayError("failed to delete %s: %s" % (item["path"], exc))

    deleted_count = sum(1 for item in deletion_actions if item["action"] == "delete")
    missing_count = sum(1 for item in deletion_actions if item["action"] == "already_missing")
    result = {
        "overlay": os.path.basename(overlay_abs),
        "project": os.path.basename(project),
        "dry_run": bool(dry_run),
        "files": len(applied),
        "total_bytes": sum(item["bytes"] for item in applied),
        "applied": applied,
        "deletions_requested": len(deletion_actions),
        "deleted": deleted_count,
        "already_missing": missing_count,
        "deletions": deletion_actions,
    }
    manifest_text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if manifest and not dry_run:
        os.makedirs(os.path.dirname(os.path.abspath(manifest)), exist_ok=True)
        with open(manifest, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(manifest_text)
    for item in applied:
        print("overlay: %s %s (%d bytes, sha256 %s)" % (item["action"], item["path"], item["bytes"], item["sha256"]))
    for item in deletion_actions:
        if item["action"] == "delete":
            print("overlay: delete %s (%d bytes, sha256 %s)" % (item["path"], item["bytes"], item["sha256"]))
        else:
            print("overlay: already_missing %s" % item["path"])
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
