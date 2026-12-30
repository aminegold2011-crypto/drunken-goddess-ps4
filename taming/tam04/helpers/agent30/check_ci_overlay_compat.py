#!/usr/bin/env python3
"""Independent tam04 overlay compatibility check against a CI checkout.

This helper complements (does not replace) the CI repository's own
validate_taming_project.py and taming/tam04/verify_project.py.  It checks the
specific contract that broke when CI main advanced from 8a37e22 to 4fcdb10:

  * no prepare/validate DROP_FILES path may exist in the prepared project or in
    the copy-only overlay;
  * every .cs has a .cs.meta and every .cs.meta has a .cs (no orphan metas);
  * no zero-byte .cs remains;
  * overlay/manifest.json (when present) matches the overlay bytes exactly;
  * meta GUIDs are unique in the merged view.

The DROP_FILES and DROPPED_FILES sets are read from the CI checkout with ast,
so the check follows CI without hard-coded drift.  It never writes to either
input tree.

Usage:
  python check_ci_overlay_compat.py \
      --prepared C:/taming/proj-main \
      --overlay C:/taming/wt-a794/taming/project \
      --ci-repo C:/taming/ci-repo \
      --json-out report.json

  python check_ci_overlay_compat.py --self-test
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

PAYLOAD_ROOTS = ("Assets", "Packages", "ProjectSettings")
ALLOWED_OVERLAY_ENTRIES = set(PAYLOAD_ROOTS) | {"README.md", "manifest.json"}
GUID_RE = re.compile(r"^guid: ([0-9a-f]{32})\r?$", re.M)

# Fallback for offline use; --ci-repo is preferred so these follow CI main.
CI_4FCDB10_DROP_FILES = {
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
}
CI_4FCDB10_DROPPED_FILES = CI_4FCDB10_DROP_FILES | {
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
}


def posix_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def walk_files(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            path = Path(dirpath) / name
            files[posix_rel(path, root)] = path
    return files


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_ci_drop_sets(ci_repo: Path) -> tuple[set[str], set[str]]:
    scripts = ci_repo / "scripts" / "taming"
    result: dict[str, set[str]] = {}
    for filename, symbol in (
        ("prepare_project.py", "DROP_FILES"),
        ("validate_taming_project.py", "DROPPED_FILES"),
    ):
        path = scripts / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        found = None
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == symbol:
                    value = ast.literal_eval(node.value)
                    if not isinstance(value, (set, frozenset, list, tuple)):
                        raise ValueError(f"{filename}:{symbol} is not a literal collection")
                    found = set(value)
        if found is None:
            raise ValueError(f"{filename}: {symbol} assignment not found")
        result[symbol] = found
    return result["DROP_FILES"], result["DROPPED_FILES"]


def load_overlay(overlay: Path) -> tuple[dict[str, Path], list[str]]:
    """Return payload files and unexpected top-level entries."""
    actual = walk_files(overlay)
    unexpected = sorted(
        entry.name for entry in overlay.iterdir()
        if entry.name not in ALLOWED_OVERLAY_ENTRIES
    )
    payload = {
        rel: path for rel, path in actual.items()
        if rel.split("/", 1)[0] in PAYLOAD_ROOTS
    }
    return payload, unexpected


def check_overlay_manifest(overlay: Path, payload: dict[str, Path]) -> tuple[list[str], dict]:
    manifest_path = overlay / "manifest.json"
    summary: dict = {"present": manifest_path.is_file()}
    errors: list[str] = []
    if not manifest_path.is_file():
        return errors, summary
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files")
    if not isinstance(files, list):
        return ["overlay manifest.json has no files list"], summary
    listed = {}
    for item in files:
        listed[item["path"]] = item
    actual_paths = set(payload)
    listed_paths = set(listed)
    missing_from_disk = sorted(listed_paths - actual_paths)
    missing_from_manifest = sorted(actual_paths - listed_paths)
    if missing_from_disk:
        errors.append(f"manifest lists paths absent from overlay: {missing_from_disk[:10]}")
    if missing_from_manifest:
        errors.append(f"overlay paths absent from manifest: {missing_from_manifest[:10]}")
    for rel in sorted(actual_paths & listed_paths):
        item = listed[rel]
        path = payload[rel]
        actual_bytes = path.stat().st_size
        if item.get("bytes") != actual_bytes:
            errors.append(
                f"manifest bytes mismatch for {rel}: listed={item.get('bytes')} actual={actual_bytes}"
            )
        actual_sha = sha256_file(path)
        if item.get("sha256") != actual_sha:
            errors.append(f"manifest sha256 mismatch for {rel}")
    total_bytes = sum(path.stat().st_size for path in payload.values())
    if manifest.get("file_count") != len(payload):
        errors.append(
            f"manifest file_count mismatch: listed={manifest.get('file_count')} actual={len(payload)}"
        )
    if manifest.get("total_bytes") != total_bytes:
        errors.append(
            f"manifest total_bytes mismatch: listed={manifest.get('total_bytes')} actual={total_bytes}"
        )
    summary.update({
        "file_count": len(payload),
        "total_bytes": total_bytes,
        "manifest_file_count": manifest.get("file_count"),
        "manifest_total_bytes": manifest.get("total_bytes"),
        "sha256": sha256_file(manifest_path),
    })
    return errors, summary


def run_check(
    prepared: Path,
    overlay: Path,
    drop_files: set[str],
    dropped_files: set[str],
) -> dict:
    prepared_files = walk_files(prepared)
    payload, unexpected = load_overlay(overlay)
    overlay_files = walk_files(overlay)
    forbidden = sorted(drop_files | dropped_files)

    prepared_forbidden = sorted(rel for rel in forbidden if rel in prepared_files)
    overlay_forbidden = sorted(rel for rel in forbidden if rel in overlay_files)

    # Merged logical view: overlay payload replaces same-named prepared files.
    merged_paths = set(prepared_files) | set(payload)
    merged_size: dict[str, int] = {
        rel: path.stat().st_size for rel, path in prepared_files.items()
    }
    merged_size.update({rel: path.stat().st_size for rel, path in payload.items()})
    merged_forbidden = sorted(rel for rel in forbidden if rel in merged_paths)

    cs_files = sorted(rel for rel in merged_paths if rel.endswith(".cs"))
    cs_meta_files = sorted(rel for rel in merged_paths if rel.endswith(".cs.meta"))
    cs_set = set(cs_files)
    cs_meta_set = set(cs_meta_files)
    zero_byte_cs = sorted(rel for rel in cs_files if merged_size[rel] == 0)
    missing_cs_meta = sorted(rel for rel in cs_files if rel + ".meta" not in cs_meta_set)
    orphan_cs_meta = sorted(rel for rel in cs_meta_files if rel[:-5] not in cs_set)

    # GUID uniqueness across all .meta files in the merged view.
    meta_files = sorted(rel for rel in merged_paths if rel.endswith(".meta"))
    seen_guids: dict[str, str] = {}
    duplicate_guids: list[dict] = []
    for rel in meta_files:
        path = payload[rel] if rel in payload else prepared_files[rel]
        text = path.read_text(encoding="utf-8", errors="replace")
        match = GUID_RE.search(text)
        if not match:
            continue
        guid = match.group(1)
        if guid in seen_guids:
            duplicate_guids.append(
                {"guid": guid, "first": seen_guids[guid], "second": rel}
            )
        else:
            seen_guids[guid] = rel

    manifest_errors, manifest_summary = check_overlay_manifest(overlay, payload)

    errors: list[str] = []
    if unexpected:
        errors.append(f"unexpected top-level overlay entries: {unexpected}")
    if prepared_forbidden:
        errors.append(f"prepared project contains DROP_FILES paths: {prepared_forbidden}")
    if overlay_forbidden:
        errors.append(f"overlay contains DROP_FILES paths: {overlay_forbidden}")
    if merged_forbidden:
        errors.append(f"merged project contains DROP_FILES paths: {merged_forbidden}")
    if zero_byte_cs:
        errors.append(f"zero-byte .cs files remain: {zero_byte_cs}")
    if orphan_cs_meta:
        errors.append(f"orphan .cs.meta files (no matching .cs): {orphan_cs_meta}")
    if missing_cs_meta:
        errors.append(f".cs files missing .cs.meta: {missing_cs_meta[:10]} (total {len(missing_cs_meta)})")
    if duplicate_guids:
        errors.append(f"duplicate meta GUIDs: {duplicate_guids[:5]} (total {len(duplicate_guids)})")
    errors.extend(manifest_errors)

    payload_bytes = sum(path.stat().st_size for path in payload.values())
    overlay_adds = sorted(set(payload) - set(prepared_files))
    overlay_replaces = sorted(set(payload) & set(prepared_files))

    return {
        "ok": not errors,
        "prepared": str(prepared),
        "overlay": str(overlay),
        "errors": errors,
        "forbidden_paths_checked": forbidden,
        "prepared_files": len(prepared_files),
        "overlay_payload_files": len(payload),
        "overlay_payload_bytes": payload_bytes,
        "overlay_adds": len(overlay_adds),
        "overlay_replaces": len(overlay_replaces),
        "overlay_manifest": manifest_summary,
        "merged_files": len(merged_paths),
        "cs_files": len(cs_files),
        "cs_meta_files": len(cs_meta_files),
        "zero_byte_cs": zero_byte_cs,
        "orphan_cs_meta": orphan_cs_meta,
        "missing_cs_meta_count": len(missing_cs_meta),
        "zero_byte_cs_count": len(zero_byte_cs),
        "orphan_cs_meta_count": len(orphan_cs_meta),
        "duplicate_guid_count": len(duplicate_guids),
        "prepared_forbidden": prepared_forbidden,
        "overlay_forbidden": overlay_forbidden,
        "merged_forbidden": merged_forbidden,
    }


def write_meta(path: Path, guid: str = "0123456789abcdef0123456789abcdef") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "fileFormatVersion: 2\n"
        f"guid: {guid}\n"
        "MonoImporter:\n"
        "  serializedVersion: 2\n",
        encoding="utf-8",
        newline="\n",
    )


def self_test() -> dict:
    forbidden = {
        "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
        "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
    }
    with tempfile.TemporaryDirectory(prefix="tam04-agent30-selftest-") as tmp:
        base = Path(tmp)

        def make_project(name: str, extra_zero_byte: bool = False) -> Path:
            project = base / name
            (project / "Assets" / "Scripts").mkdir(parents=True)
            (project / "Assets" / "Foo.cs").write_text("class Foo {}\n", encoding="utf-8")
            write_meta(project / "Assets" / "Foo.cs.meta", "a" * 32)
            (project / "Assets" / "Bar.cs").write_text("class Bar {}\n", encoding="utf-8")
            if extra_zero_byte:
                (project / "Assets" / "Empty.cs").write_text("", encoding="utf-8")
                write_meta(project / "Assets" / "Empty.cs.meta", "b" * 32)
            return project

        clean = make_project("prepared-clean")
        with_zero_byte = make_project("prepared-zero-byte", extra_zero_byte=True)
        good_overlay = base / "overlay-good"
        write_meta(good_overlay / "Assets" / "Bar.cs.meta", "c" * 32)

        bad_overlay = base / "overlay-bad"
        write_meta(
            bad_overlay / "Assets" / "Scripts" / "Assembly-CSharp" / "_PrivateImplementationDetails_.cs.meta",
            "d" * 32,
        )

        clean_good = run_check(clean, good_overlay, forbidden, forbidden)
        zero_byte_result = run_check(with_zero_byte, good_overlay, forbidden, forbidden)
        bad = run_check(clean, bad_overlay, forbidden, forbidden)
        checks = {
            "clean_fixed_overlay_passes": clean_good["ok"],
            "zero_byte_prepared_fails": not zero_byte_result["ok"] and any(
                "zero-byte" in err for err in zero_byte_result["errors"]),
            "orphan_meta_overlay_fails": not bad["ok"] and any(
                "orphan .cs.meta" in err for err in bad["errors"]),
            "forbidden_overlay_fails": not bad["ok"] and any(
                "overlay contains DROP_FILES" in err for err in bad["errors"]),
        }
        return {"ok": all(checks.values()), "checks": checks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, help="prepared Unity project (before overlay)")
    parser.add_argument("--overlay", type=Path, help="overlay root (contains Assets/Packages/ProjectSettings)")
    parser.add_argument("--ci-repo", type=Path, help="CI repo checkout with scripts/taming/*.py")
    parser.add_argument("--drop-files", type=Path, help="optional JSON file overriding drop sets")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1

    if not args.prepared or not args.overlay:
        parser.error("--prepared and --overlay are required unless --self-test is used")

    if args.ci_repo:
        drop_files, dropped_files = read_ci_drop_sets(args.ci_repo)
        drop_source = str(args.ci_repo)
    elif args.drop_files:
        raw = json.loads(args.drop_files.read_text(encoding="utf-8"))
        drop_files = set(raw["DROP_FILES"])
        dropped_files = set(raw["DROPPED_FILES"])
        drop_source = str(args.drop_files)
    else:
        # Current CI main 4fcdb10 sets, for offline use.
        drop_files = set(CI_4FCDB10_DROP_FILES)
        dropped_files = set(CI_4FCDB10_DROPPED_FILES)
        drop_source = "builtin CI 4fcdb10"

    result = run_check(args.prepared, args.overlay, drop_files, dropped_files)
    result["drop_file_source"] = drop_source
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    status = "PASS" if result["ok"] else "FAIL"
    print(
        f"[agent30-ci-compat] {status}: overlay_files={result['overlay_payload_files']} "
        f"bytes={result['overlay_payload_bytes']} adds={result['overlay_adds']} "
        f"replaces={result['overlay_replaces']} merged_cs={result['cs_files']} "
        f"missing_cs_meta={result['missing_cs_meta_count']} "
        f"orphan_cs_meta={result['orphan_cs_meta_count']} "
        f"zero_byte_cs={result['zero_byte_cs_count']} "
        f"duplicate_guid={result['duplicate_guid_count']}"
    )
    for error in result["errors"]:
        print(f"[agent30-ci-compat] ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
