#!/usr/bin/env python3
"""Apply the agent-19 tam04 slice patch to a prepared Taming Unity project.

Patches (idempotent, text only):
  1. ProjectSettings/ProjectVersion.txt
       Add the missing Unity 6000.0.85f1 changeset line
       `m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)`.
       Canonical content lives in patches/ProjectSettings/ProjectVersion.txt.
  2. ProjectSettings/EditorBuildSettings.asset
       On the fresh export artifact 18249570915 the 9-scene list is already
       self-consistent (enabled=1, guid == scene .meta guid); this step is a
       no-op there. If a different rehearsal export has a stale scene GUID
       (or enabled=0) for a build-list path, rewrite guid from the scene
       .meta and set enabled to 1. Path order is not rewritten; audit
       reports list/order mismatches.

Usage:
  apply_agent19_patch.py <UnityProject> [--check] [--json-out FILE]
Exit: 0 success; --check exits 1 when a change would be made; errors exit 2.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATCH_VERSION = os.path.join(HERE, "patches", "ProjectSettings", "ProjectVersion.txt")
EXPECTED_VERSION = "6000.0.85f1"
EXPECTED_REVISION = "ee7790f1426a"

EBS_ENTRY_RE = re.compile(
    r"(?m)^(  - enabled:[ \t]*)(\d+)([ \t]*\r?\n"
    r"    path:[ \t]*)([^\r\n]+?)([ \t]*\r?\n"
    r"    guid:[ \t]*)([0-9a-f]{32})([ \t]*\r?)$"
)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def meta_guid(meta_path):
    if not os.path.isfile(meta_path):
        return None
    raw = read_bytes(meta_path)[:4096].decode("utf-8", "replace")
    m = re.search(r"(?m)^guid: ([0-9a-f]{32})[ \t]*\r?$", raw)
    return m.group(1) if m else None


def patch_project_version(project, check):
    target_rel = "ProjectSettings/ProjectVersion.txt"
    target = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    result = {
        "target": target_rel,
        "exists": os.path.isfile(target),
        "changed": False,
        "before_sha256": None,
        "after_sha256": None,
        "before_bytes": None,
        "after_bytes": None,
        "notes": [],
    }
    if not os.path.isfile(target):
        raise RuntimeError("%s missing" % target_rel)
    before = read_bytes(target)
    result["before_sha256"] = sha256_bytes(before)
    result["before_bytes"] = len(before)
    after = before
    text = before.decode("utf-8", "replace")
    m_ver = re.search(r"(?m)^m_EditorVersion:[ \t]*(\S+)[ \t]*\r?$", text)
    if not m_ver or m_ver.group(1) != EXPECTED_VERSION:
        raise RuntimeError(
            "%s m_EditorVersion is %r, expected %s; refusing to patch another Unity version"
            % (target_rel, m_ver.group(1) if m_ver else None, EXPECTED_VERSION)
        )
    canonical = read_bytes(PATCH_VERSION).replace(b"\r\n", b"\n")
    if not canonical.endswith(b"\n"):
        canonical += b"\n"
    rev_line = b"m_EditorVersionWithRevision: %s (%s)" % (
        EXPECTED_VERSION.encode(), EXPECTED_REVISION.encode())
    if after == canonical:
        result["notes"].append("already canonical (version + revision line)")
    else:
        rev_existing = re.search(
            rb"(?m)^m_EditorVersionWithRevision:[ \t]*.*$", after)
        if rev_existing:
            after = after[:rev_existing.start()] + rev_line + after[rev_existing.end():]
            result["notes"].append("replaced existing m_EditorVersionWithRevision line")
        else:
            if not after.endswith(b"\n"):
                after += b"\n"
            after += rev_line + b"\n"
            result["notes"].append("appended m_EditorVersionWithRevision line")
        # Normalize CRLF just in case the input used it.
        after = after.replace(b"\r\n", b"\n")
        result["changed"] = after != before
    result["after_sha256"] = sha256_bytes(after)
    result["after_bytes"] = len(after)
    if result["changed"] and not check:
        with open(target, "wb") as handle:
            handle.write(after)
    return result


def patch_editor_build_settings(project, check):
    target_rel = "ProjectSettings/EditorBuildSettings.asset"
    target = os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset")
    result = {
        "target": target_rel,
        "exists": os.path.isfile(target),
        "changed": False,
        "before_sha256": None,
        "after_sha256": None,
        "before_bytes": None,
        "after_bytes": None,
        "changes": [],
        "notes": [],
    }
    if not os.path.isfile(target):
        raise RuntimeError("%s missing" % target_rel)
    before = read_bytes(target)
    result["before_sha256"] = sha256_bytes(before)
    result["before_bytes"] = len(before)
    text = before.decode("utf-8", "replace")
    newline = "\r\n" if "\r\n" in text else "\n"
    fixes = []

    def repl(m):
        enabled, path, guid = m.group(2), m.group(4), m.group(6)
        meta_path = os.path.join(project, *path.split("/")) + ".meta"
        mg = meta_guid(meta_path)
        new_enabled = enabled
        new_guid = guid
        if mg and mg != guid:
            new_guid = mg
        if new_enabled != "1":
            new_enabled = "1"
        if new_guid != guid or new_enabled != enabled:
            fixes.append({
                "path": path,
                "enabled_before": enabled,
                "enabled_after": new_enabled,
                "guid_before": guid,
                "guid_after": new_guid,
            })
        return (
            m.group(1) + new_enabled + m.group(3) + path + m.group(5)
            + new_guid + m.group(7)
        )

    new_text = EBS_ENTRY_RE.sub(repl, text)
    if fixes:
        result["changes"] = fixes
        result["changed"] = True
        result["after_sha256"] = sha256_bytes(new_text.encode("utf-8"))
        result["after_bytes"] = len(new_text.encode("utf-8"))
        if not check:
            with open(target, "wb") as handle:
                handle.write(new_text.encode("utf-8"))
    else:
        result["after_sha256"] = result["before_sha256"]
        result["after_bytes"] = result["before_bytes"]
        result["notes"].append("no build-list guid/enabled drift; no-op")
    return result


def apply(project, check=False):
    project = os.path.abspath(project)
    out = {
        "schema": "taming.tam04.agent19.patch.v1",
        "project": project,
        "check": check,
        "patches": [],
        "changed": False,
    }
    for fn in (patch_project_version, patch_editor_build_settings):
        r = fn(project, check)
        out["patches"].append(r)
        out["changed"] = out["changed"] or r["changed"]
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("project")
    parser.add_argument("--check", action="store_true",
                        help="dry-run: report needed changes without writing; exit 1 if dirty")
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)
    try:
        result = apply(args.project, args.check)
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.json_out:
        out = os.path.abspath(args.json_out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")
    for p in result["patches"]:
        state = "CHANGED" if p["changed"] else "UNCHANGED"
        print("[agent19-patch] %-42s %s %s -> %s"
              % (p["target"], state, p["before_sha256"][:16], p["after_sha256"][:16]))
        for note in p.get("notes", []):
            print("  note: " + note)
        for ch in p.get("changes", []):
            print("  fix: %(path)s enabled %(enabled_before)s->%(enabled_after)s "
                  "guid %(guid_before)s->%(guid_after)s" % ch)
    print("[agent19-patch] changed=%s (check=%s)" % (result["changed"], args.check))
    if args.check and result["changed"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
