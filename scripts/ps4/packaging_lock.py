#!/usr/bin/env python3
"""Declared packaging-input lock for a PS4 release build (task fix11).

The canonical v2.1 release was packaged from a host tree with 321 staged
extra files (7 GNM shaders + 313 --extra-file paths + assets prepared-movies
manifest) and 3 boot-pin files supplied from undeclared host directories.
This module turns those inputs into one committed, hash-pinned declaration
(``analysis/packaging/release_inputs.lock.json``) and verifies every byte
before packaging.

Origins
-------
* ``repo``   - file committed in the git checkout at the declared build
               commit (``stage_path`` == repository path).
* ``bundle`` - file from the validated bundle-v2 payload directory
               (``path`` relative to the bundle root, e.g. ``video/movie_00.mp4``).
* ``inputs`` - external runtime input under ``PS4_INPUTS_ROOT``
               (``path`` relative to that root; currently only the 47 baked
               font-atlas pages ``analysis/fonts/atlas/font_atlas_NNN.r8``).
* shaders    - the 7 GNM ``.sb`` binaries committed under
               ``analysis/packaging/shaders/gnm`` and cross-checked against
               its ``shader-manifest.json``.

The lock is fail-closed: any missing file, byte-count change, SHA-256 change
or manifest mismatch aborts before staging.  The public summary (no host
paths, no file records) is embedded in ``package-report.json`` and
``build-info.txt``.

CLI
---
    # verify a lock against a checkout / bundle / external inputs root
    python scripts/ps4/packaging_lock.py verify \\
        --lock analysis/packaging/release_inputs.lock.json \\
        --repo-root . --bundle-dir <bundle_v2> --inputs-root <runtime_inputs> \\
        --out packaging-inputs.json

    # (maintainers) regenerate the lock from a legacy HOST<TAB>STAGE TSV
    python scripts/ps4/packaging_lock.py write \\
        --repo-root . --bundle-dir <bundle_v2> --inputs-root <runtime_inputs> \\
        --extras-tsv <extra_files_313.tsv> \\
        --out analysis/packaging/release_inputs.lock.json
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

LOCK_SCHEMA = "dg.ps4-packaging-lock/1"
DEFAULT_LOCK_REL = "analysis/packaging/release_inputs.lock.json"
PREPARED_MANIFEST_REPO_PATH = "analysis/video/prepared_movies_manifest.json"
SHADER_DIR_REPO_PATH = "analysis/packaging/shaders/gnm"
SHADER_MANIFEST_NAME = "shader-manifest.json"
FONT_ATLAS_FRAGMENT_REPO_PATH = "analysis/fonts/font_atlas_fragment.json"
ORIGINS = ("repo", "bundle", "inputs")


class LockError(RuntimeError):
    """Declared packaging inputs are missing, malformed or hash-mismatched."""


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_rel(rel: str, *, what: str) -> str:
    if not isinstance(rel, str) or not rel:
        raise LockError(f"{what}: empty path")
    pure = PurePosixPath(rel)
    if pure.is_absolute() or ".." in pure.parts or "\\" in rel:
        raise LockError(f"{what}: unsafe relative path {rel!r}")
    return pure.as_posix()


def _resolve(root: Path, rel: str, *, what: str) -> Path:
    return Path(root).joinpath(*PurePosixPath(_safe_rel(rel, what=what)).parts)


def _check_file(path: Path, *, bytes_wanted: int, sha_wanted: str, label: str) -> list[str]:
    if not path.is_file():
        return [f"{label}: missing file {path}"]
    size = path.stat().st_size
    if size != bytes_wanted:
        return [f"{label}: size {size} != locked {bytes_wanted} ({path})"]
    digest = sha256_file(path)
    if digest != sha_wanted:
        return [f"{label}: sha256 {digest} != locked {sha_wanted} ({path})"]
    return []


def load_lock(lock_path: Path) -> dict:
    path = Path(lock_path)
    if not path.is_file():
        raise LockError(f"packaging lock not found: {path}")
    try:
        lock = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LockError(f"cannot parse packaging lock {path}: {exc}") from exc
    if not isinstance(lock, dict) or lock.get("schema") != LOCK_SCHEMA:
        raise LockError(
            f"{path}: schema must be {LOCK_SCHEMA!r} (got {lock.get('schema') if isinstance(lock, dict) else type(lock).__name__!r})"
        )
    for key in ("extras", "shaders", "prepared_movies_manifest", "counts", "totals"):
        if key not in lock:
            raise LockError(f"{path}: missing lock section {key!r}")
    if not isinstance(lock["extras"], list) or not isinstance(lock["shaders"], dict):
        raise LockError(f"{path}: malformed extras/shaders sections")
    seen: set[str] = set()
    for rec in lock["extras"]:
        if not isinstance(rec, dict):
            raise LockError(f"{path}: extras entry is not an object")
        for field in ("stage_path", "origin", "path", "bytes", "sha256"):
            if field not in rec:
                raise LockError(f"{path}: extras entry missing {field!r}")
        if rec["origin"] not in ORIGINS:
            raise LockError(f"{path}: bad extras origin {rec['origin']!r}")
        stage = _safe_rel(rec["stage_path"], what="lock extras stage_path")
        if stage in seen:
            raise LockError(f"{path}: duplicate extras stage_path {stage!r}")
        seen.add(stage)
        _safe_rel(rec["path"], what=f"lock extras path for {stage}")
        if not isinstance(rec["bytes"], int) or rec["bytes"] <= 0:
            raise LockError(f"{path}: bad bytes for {stage!r}")
        sha = rec["sha256"]
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise LockError(f"{path}: bad sha256 for {stage!r}")
    return lock


def verify_lock(
    lock_path: Path,
    *,
    repo_root: Path,
    bundle_dir: Path | None = None,
    inputs_root: Path | None = None,
    max_errors: int = 20,
) -> dict:
    """Verify every locked input; return records + public summary."""
    lock_path = Path(lock_path)
    lock = load_lock(lock_path)
    repo_root = Path(repo_root)
    if not repo_root.is_dir():
        raise LockError(f"repo root is not a directory: {repo_root}")
    bundle_dir = Path(bundle_dir) if bundle_dir is not None else None
    inputs_root = Path(inputs_root) if inputs_root is not None else None

    lock_bytes = lock_path.read_bytes()
    errors: list[str] = []
    extra_records: list[dict] = []
    shader_records: list[dict] = []
    origins: Counter[str] = Counter()

    needs_bundle = any(rec["origin"] == "bundle" for rec in lock["extras"])
    needs_inputs = any(rec["origin"] == "inputs" for rec in lock["extras"])
    if needs_bundle and bundle_dir is None:
        raise LockError("packaging lock requires --bundle-dir (locked extras reference bundle payloads)")
    if needs_inputs and inputs_root is None:
        raise LockError(
            "packaging lock requires PS4_INPUTS_ROOT/--inputs-root for "
            f"{sum(1 for r in lock['extras'] if r['origin'] == 'inputs')} locked external inputs "
            "(baked font-atlas pages under analysis/fonts/atlas/*.r8)"
        )

    for rec in lock["extras"]:
        stage = rec["stage_path"]
        origin = rec["origin"]
        rel = rec["path"]
        if origin == "repo":
            root = repo_root
        elif origin == "bundle":
            root = bundle_dir  # type: ignore[assignment]
        else:
            root = inputs_root  # type: ignore[assignment]
        source = _resolve(root, rel, what=f"lock {origin} path for {stage}")
        errors.extend(_check_file(source, bytes_wanted=rec["bytes"], sha_wanted=rec["sha256"],
                                  label=f"extra[{stage}] ({origin}:{rel})"))
        origins[origin] += 1
        extra_records.append({
            "path": stage,
            "kind": "extra",
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            "source": source,
            "origin": origin,
        })
        if len(errors) >= max_errors:
            break

    # Prepared movies manifest block: in-tree file must match and every
    # declared stage copy must resolve to a locked extra with the same hash.
    prep = lock["prepared_movies_manifest"]
    prep_path = _resolve(repo_root, prep["repo_path"], what="prepared_movies_manifest repo_path")
    errors.extend(_check_file(prep_path, bytes_wanted=prep["bytes"], sha_wanted=prep["sha256"],
                              label=f"prepared_movies_manifest[{prep['repo_path']}]"))
    locked_by_stage = {rec["stage_path"]: rec for rec in lock["extras"]}
    for stage in prep.get("stage_paths", []):
        rec = locked_by_stage.get(stage)
        if rec is None:
            errors.append(f"prepared_movies_manifest stage copy {stage!r} missing from lock extras")
            continue
        if rec["origin"] != "repo" or rec["path"] != prep["repo_path"] or rec["sha256"] != prep["sha256"]:
            errors.append(
                f"prepared_movies_manifest stage copy {stage!r} must map to repo:{prep['repo_path']} "
                f"with locked sha256 {prep['sha256']}"
            )

    # Shaders: every locked .sb must match its committed repo file and the
    # committed shader-manifest.json must agree with both.
    shaders = lock["shaders"]
    shader_dir_rel = _safe_rel(shaders.get("dir", SHADER_DIR_REPO_PATH), what="shaders.dir")
    manifest_rel = _safe_rel(shaders.get("manifest", f"{shader_dir_rel}/{SHADER_MANIFEST_NAME}"),
                             what="shaders.manifest")
    manifest_path = _resolve(repo_root, manifest_rel, what="shader manifest")
    errors.extend(_check_file(manifest_path, bytes_wanted=shaders["manifest_bytes"],
                              sha_wanted=shaders["manifest_sha256"], label="shader-manifest.json"))
    manifest_entries: dict[str, dict] = {}
    if manifest_path.is_file():
        try:
            manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            for entry in manifest_raw.get("shaders", []):
                manifest_entries[str(entry.get("file"))] = entry
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"shader-manifest.json unreadable: {exc}")
    locked_shader_names = set()
    for rec in shaders.get("entries", []):
        name = _safe_rel(rec["name"], what="shader name")
        if "/" in name:
            raise LockError(f"shader entry name must be a plain filename: {name!r}")
        locked_shader_names.add(name)
        repo_rel = _safe_rel(rec.get("repo_path", f"{shader_dir_rel}/{name}"), what=f"shader repo_path {name}")
        stage = _safe_rel(rec.get("stage_path", f"assets/shaders/{name}"), what=f"shader stage_path {name}")
        source = _resolve(repo_root, repo_rel, what=f"shader repo_path {name}")
        errors.extend(_check_file(source, bytes_wanted=rec["bytes"], sha_wanted=rec["sha256"],
                                  label=f"shader[{name}]"))
        mrec = manifest_entries.get(name)
        if mrec is None:
            errors.append(f"shader[{name}] missing from shader-manifest.json")
        else:
            if mrec.get("sha256") != rec["sha256"] or mrec.get("size") != rec["bytes"]:
                errors.append(
                    f"shader[{name}] manifest mismatch: manifest {mrec.get('sha256')}/{mrec.get('size')} "
                    f"!= lock {rec['sha256']}/{rec['bytes']}"
                )
        shader_records.append({
            "path": stage,
            "kind": "shader",
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            "source": source,
            "origin": "repo-shader",
        })
    missing_in_lock = sorted(set(manifest_entries) - locked_shader_names)
    if manifest_entries and missing_in_lock:
        errors.append(f"shader-manifest.json lists files missing from lock: {missing_in_lock}")
    if len(shader_records) != int(lock.get("counts", {}).get("shaders", len(shader_records))):
        errors.append(
            f"shader count mismatch: lock section lists {len(shader_records)}, "
            f"counts says {lock.get('counts', {}).get('shaders')}"
        )

    # The 47 baked font-atlas pages are cross-checked against the committed
    # font_atlas_fragment.json when that fragment is present in the repo.
    fragment_path = _resolve(repo_root, FONT_ATLAS_FRAGMENT_REPO_PATH,
                             what="font_atlas_fragment.json")
    if fragment_path.is_file():
        try:
            fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
            expected_atlas = {
                str(entry.get("source", "")).split("/")[-1]: entry.get("sha256")
                for entry in fragment.get("entries", [])
                if entry.get("type") == "texture"
            }
            for rec in lock["extras"]:
                if rec["origin"] != "inputs":
                    continue
                name = PurePosixPath(rec["stage_path"]).name
                if not name.startswith("font_atlas_") or not name.endswith(".r8"):
                    continue
                want = expected_atlas.get(name)
                if want is None:
                    errors.append(f"atlas page {name} not present in {FONT_ATLAS_FRAGMENT_REPO_PATH}")
                elif want != rec["sha256"]:
                    errors.append(
                        f"atlas page {name} lock sha256 {rec['sha256']} != fragment {want}"
                    )
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{FONT_ATLAS_FRAGMENT_REPO_PATH} unreadable: {exc}")

    if errors:
        shown = "; ".join(errors[: max_errors])
        more = f" (+{len(errors) - max_errors} more)" if len(errors) > max_errors else ""
        raise LockError(f"packaging lock verification failed ({len(errors)} problem(s)): {shown}{more}")

    extra_bytes = sum(r["bytes"] for r in extra_records)
    shader_bytes = sum(r["bytes"] for r in shader_records)
    counts = {
        "extras": len(extra_records),
        "shaders": len(shader_records),
        "origin_repo": origins.get("repo", 0),
        "origin_bundle": origins.get("bundle", 0),
        "origin_inputs": origins.get("inputs", 0),
        "total_staged": len(extra_records) + len(shader_records),
    }
    totals = {
        "extras_bytes": extra_bytes,
        "shaders_bytes": shader_bytes,
        "total_bytes": extra_bytes + shader_bytes,
    }
    expected_counts = lock.get("counts", {})
    expected_totals = lock.get("totals", {})
    for key, value in counts.items():
        if expected_counts.get(key) != value:
            raise LockError(
                f"lock counts.{key}={expected_counts.get(key)!r} but verified {value}"
            )
    for key, value in totals.items():
        if expected_totals.get(key) != value:
            raise LockError(
                f"lock totals.{key}={expected_totals.get(key)!r} but verified {value}"
            )
    return {
        "schema": LOCK_SCHEMA,
        "label": lock.get("label"),
        "lock_path": str(lock_path),
        "lock_bytes": len(lock_bytes),
        "lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "verified": True,
        "counts": counts,
        "totals": totals,
        "prepared_movies_manifest": {
            "repo_path": prep["repo_path"],
            "bytes": prep["bytes"],
            "sha256": prep["sha256"],
            "stage_paths": list(prep.get("stage_paths", [])),
        },
        "shader_manifest": {
            "repo_path": manifest_rel,
            "bytes": shaders["manifest_bytes"],
            "sha256": shaders["manifest_sha256"],
        },
        "inputs_root_used": str(inputs_root) if inputs_root else None,
        "bundle_dir_used": str(bundle_dir) if bundle_dir else None,
        "extra_records": extra_records,
        "shader_records": shader_records,
    }


def public_summary(summary: dict, *, repo_root: Path | None = None) -> dict:
    """JSON-safe summary without host absolute roots or per-file source paths."""
    lock_path = summary["lock_path"]
    lock_rel = Path(lock_path).name
    if repo_root is not None:
        try:
            lock_rel = Path(lock_path).resolve().relative_to(Path(repo_root).resolve()).as_posix()
        except ValueError:
            pass
    return {
        "schema": summary["schema"],
        "label": summary.get("label"),
        "lock_path": lock_rel,
        "lock_bytes": summary["lock_bytes"],
        "lock_sha256": summary["lock_sha256"],
        "verified": True,
        "counts": dict(summary["counts"]),
        "totals": dict(summary["totals"]),
        "prepared_movies_manifest": dict(summary["prepared_movies_manifest"]),
        "shader_manifest": dict(summary["shader_manifest"]),
    }


def write_extra_tsv(summary: dict, out_path: Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for rec in summary["shader_records"] + summary["extra_records"]:
        lines.append(f"{Path(rec['source'])}\t{rec['path']}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out_path


# ---------------------------------------------------------------------------
# Lock generation (maintainers)
# ---------------------------------------------------------------------------


def _classify_extra(
    *,
    stage: str,
    repo_root: Path,
    bundle_dir: Path,
    inputs_root: Path | None,
    host_path: Path | None,
    prepared_sha: str,
    prepared_bytes: int,
) -> dict:
    name = PurePosixPath(stage).name
    # The prepared movies manifest is staged at three paths from the one
    # committed in-tree file (analysis/video/prepared_movies_manifest.json).
    if name == "prepared_movies_manifest.json":
        return {
            "stage_path": stage,
            "origin": "repo",
            "path": PREPARED_MANIFEST_REPO_PATH,
            "bytes": prepared_bytes,
            "sha256": prepared_sha,
        }
    repo_path = _resolve(repo_root, stage, what=f"repo candidate {stage}")
    if repo_path.is_file():
        return {
            "stage_path": stage,
            "origin": "repo",
            "path": stage,
            "bytes": repo_path.stat().st_size,
            "sha256": sha256_file(repo_path),
        }
    if stage.startswith("movies/"):
        bundle_rel = f"video/{PurePosixPath(stage).name}"
        bundle_path = _resolve(bundle_dir, bundle_rel, what=f"bundle candidate {stage}")
        if bundle_path.is_file():
            return {
                "stage_path": stage,
                "origin": "bundle",
                "path": bundle_rel,
                "bytes": bundle_path.stat().st_size,
                "sha256": sha256_file(bundle_path),
            }
    if inputs_root is not None:
        input_path = _resolve(inputs_root, stage, what=f"inputs candidate {stage}")
        if input_path.is_file():
            if host_path is not None and host_path.is_file():
                if (host_path.stat().st_size != input_path.stat().st_size
                        or sha256_file(host_path) != sha256_file(input_path)):
                    raise LockError(
                        f"external input {stage} differs from legacy host file {host_path}"
                    )
            return {
                "stage_path": stage,
                "origin": "inputs",
                "path": stage,
                "bytes": input_path.stat().st_size,
                "sha256": sha256_file(input_path),
            }
    raise LockError(
        f"cannot classify extra {stage!r}: not in repo, bundle video/ or inputs root"
        + (f" (host {host_path})" if host_path else "")
    )


def build_lock(
    *,
    repo_root: Path,
    bundle_dir: Path,
    extras_tsv: Path,
    inputs_root: Path | None = None,
    shader_dir: Path | None = None,
    label: str = "dg-release-inputs-v2",
    generated_utc: str | None = None,
) -> dict:
    repo_root = Path(repo_root)
    bundle_dir = Path(bundle_dir)
    inputs_root = Path(inputs_root) if inputs_root is not None else None
    shader_dir = Path(shader_dir) if shader_dir is not None else repo_root / SHADER_DIR_REPO_PATH
    if not shader_dir.is_dir():
        raise LockError(f"shader dir not found: {shader_dir}")
    try:
        shader_dir_rel = shader_dir.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError as exc:
        raise LockError(f"shader dir must be inside the repository: {shader_dir}") from exc

    prep_path = repo_root / PREPARED_MANIFEST_REPO_PATH
    if not prep_path.is_file():
        raise LockError(f"prepared movies manifest missing: {prep_path}")
    prepared_bytes = prep_path.stat().st_size
    prepared_sha = sha256_file(prep_path)

    extras: dict[str, dict] = {}
    rows = 0
    for lineno, raw in enumerate(Path(extras_tsv).read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.rstrip("\r").split("\t")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise LockError(f"{extras_tsv}:{lineno}: expected HOST<TAB>STAGE_REL")
        host = Path(parts[0])
        stage = _safe_rel(parts[1], what=f"{extras_tsv}:{lineno}: stage")
        if stage in extras:
            raise LockError(f"{extras_tsv}:{lineno}: duplicate stage {stage!r}")
        rec = _classify_extra(
            stage=stage,
            repo_root=repo_root,
            bundle_dir=bundle_dir,
            inputs_root=inputs_root,
            host_path=host if host.is_file() else None,
            prepared_sha=prepared_sha,
            prepared_bytes=prepared_bytes,
        )
        extras[stage] = rec
        rows += 1
    # Wrapper-staged assets/prepared_movies_manifest.json copy.
    extras.setdefault("assets/prepared_movies_manifest.json", {
        "stage_path": "assets/prepared_movies_manifest.json",
        "origin": "repo",
        "path": PREPARED_MANIFEST_REPO_PATH,
        "bytes": prepared_bytes,
        "sha256": prepared_sha,
    })
    prepared_stage_paths = sorted(
        stage for stage, rec in extras.items()
        if rec["origin"] == "repo" and rec["path"] == PREPARED_MANIFEST_REPO_PATH
    )
    manifest_path = shader_dir / SHADER_MANIFEST_NAME
    if not manifest_path.is_file():
        raise LockError(f"shader manifest missing: {manifest_path}")
    manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_entries = {str(e.get("file")): e for e in manifest_raw.get("shaders", [])}
    sb_files = sorted(p.name for p in shader_dir.glob("*.sb") if p.is_file())
    if not sb_files:
        raise LockError(f"no *.sb shaders in {shader_dir}")
    if sorted(manifest_entries) != sb_files:
        raise LockError(
            f"shader-manifest.json files {sorted(manifest_entries)} != dir *.sb {sb_files}"
        )
    shader_entries = []
    for name in sb_files:
        path = shader_dir / name
        rec = {
            "name": name,
            "stage_path": f"assets/shaders/{name}",
            "repo_path": f"{shader_dir_rel}/{name}",
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        mrec = manifest_entries[name]
        if mrec.get("sha256") != rec["sha256"] or mrec.get("size") != rec["bytes"]:
            raise LockError(f"shader manifest entry for {name} disagrees with {path}")
        shader_entries.append(rec)

    extra_records = [extras[stage] for stage in sorted(extras)]
    origin_counts = Counter(rec["origin"] for rec in extra_records)
    counts = {
        "extras": len(extra_records),
        "shaders": len(shader_entries),
        "origin_repo": origin_counts.get("repo", 0),
        "origin_bundle": origin_counts.get("bundle", 0),
        "origin_inputs": origin_counts.get("inputs", 0),
        "total_staged": len(extra_records) + len(shader_entries),
    }
    totals = {
        "extras_bytes": sum(r["bytes"] for r in extra_records),
        "shaders_bytes": sum(r["bytes"] for r in shader_entries),
        "total_bytes": sum(r["bytes"] for r in extra_records) + sum(r["bytes"] for r in shader_entries),
    }
    return {
        "schema": LOCK_SCHEMA,
        "generated_utc": generated_utc or utc_now(),
        "generator": "scripts/ps4/packaging_lock.py",
        "label": label,
        "counts": counts,
        "totals": totals,
        "prepared_movies_manifest": {
            "repo_path": PREPARED_MANIFEST_REPO_PATH,
            "bytes": prepared_bytes,
            "sha256": prepared_sha,
            "stage_paths": prepared_stage_paths,
        },
        "shaders": {
            "dir": shader_dir_rel,
            "manifest": f"{shader_dir_rel}/{SHADER_MANIFEST_NAME}",
            "manifest_bytes": manifest_path.stat().st_size,
            "manifest_sha256": sha256_file(manifest_path),
            "entries": shader_entries,
        },
        "extras": extra_records,
        "legacy_tsv_rows": rows,
    }


def write_lock(lock: dict, out_path: Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return out_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write or verify the declared PS4 release packaging-input lock."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    v = sub.add_parser("verify", help="verify a lock against repo/bundle/inputs")
    v.add_argument("--lock", required=True)
    v.add_argument("--repo-root", required=True)
    v.add_argument("--bundle-dir", default=None)
    v.add_argument("--inputs-root", default=None)
    v.add_argument("--out", default=None, help="write JSON summary to this path")
    v.add_argument("--extra-list-out", default=None, help="write resolved HOST<TAB>STAGE TSV")
    v.add_argument("--quiet", action="store_true")

    w = sub.add_parser("write", help="generate a lock from a legacy HOST<TAB>STAGE TSV")
    w.add_argument("--repo-root", required=True)
    w.add_argument("--bundle-dir", required=True)
    w.add_argument("--inputs-root", default=None)
    w.add_argument("--shader-dir", default=None)
    w.add_argument("--extras-tsv", required=True)
    w.add_argument("--label", default="dg-release-inputs-v2")
    w.add_argument("--generated-utc", default=None)
    w.add_argument("--out", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "write":
            lock = build_lock(
                repo_root=Path(args.repo_root),
                bundle_dir=Path(args.bundle_dir),
                inputs_root=Path(args.inputs_root) if args.inputs_root else None,
                shader_dir=Path(args.shader_dir) if args.shader_dir else None,
                extras_tsv=Path(args.extras_tsv),
                label=args.label,
                generated_utc=args.generated_utc,
            )
            out = write_lock(lock, Path(args.out))
            print(
                f"[packaging-lock] wrote {out}: extras={lock['counts']['extras']} "
                f"(repo={lock['counts']['origin_repo']} bundle={lock['counts']['origin_bundle']} "
                f"inputs={lock['counts']['origin_inputs']}) shaders={lock['counts']['shaders']} "
                f"total_bytes={lock['totals']['total_bytes']}",
                flush=True,
            )
            return 0
        summary = verify_lock(
            Path(args.lock),
            repo_root=Path(args.repo_root),
            bundle_dir=Path(args.bundle_dir) if args.bundle_dir else None,
            inputs_root=Path(args.inputs_root) if args.inputs_root else None,
        )
        public = public_summary(summary, repo_root=Path(args.repo_root))
        public["inputs_root_used"] = summary["inputs_root_used"] is not None
        public["extra_list_out"] = str(args.extra_list_out) if args.extra_list_out else None
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(public, indent=2, sort_keys=True) + "\n",
                                encoding="utf-8", newline="\n")
        if args.extra_list_out:
            write_extra_tsv(summary, Path(args.extra_list_out))
        if not args.quiet:
            print(
                f"[packaging-lock] verified {public['lock_path']} sha256={public['lock_sha256']} "
                f"extras={public['counts']['extras']} shaders={public['counts']['shaders']} "
                f"repo={public['counts']['origin_repo']} bundle={public['counts']['origin_bundle']} "
                f"inputs={public['counts']['origin_inputs']} total_bytes={public['totals']['total_bytes']}",
                flush=True,
            )
        return 0
    except LockError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
