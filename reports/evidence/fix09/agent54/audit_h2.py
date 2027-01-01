#!/usr/bin/env python3
"""fix09 helper a54 H2 audit: canonical manifest/fragment consistency + stale pins.

Read-only audit of a repository tree (default: the tree this script lives in).
Writes a JSON evidence report (--out) and prints a short summary.

Usage:
  python audit_h2.py --repo-root C:/path/to/repo --out audit.json
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from collections import Counter

EXPECTED_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECTED_MANIFEST_BYTES = 292017
EXPECTED_FRAGMENT_SHA = "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"
EXPECTED_FRAGMENT_BYTES = 58168
EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
LOGO_IDX = (68, 69, 70)
OLD_TOKENS = {
    "old_manifest_sha_prefix": "1df0c144",
    "old_pack_digest_prefix": "0ad3fad8",
    "old_manifest_bytes": "165744",
    "action_pack_bytes": "376766973",
    "old_uniform720_fragment_sha_prefix": "326d39c7",
    "bundle_lock_fragment_sha_prefix": "7feb5f94",
    "old_fragment_sha_prefix": "2c5655b4",
    "bundle_lock_fragment_bytes_60170": "60170",
    "bundle_lock_fragment_bytes_60_170": "60,170",
}
OLD_SIZE_PATTERNS = {
    "old_fragment_bytes_58122": re.compile(r"(?<!\d)58,?122(?!\d)"),
    "old_fragment_bytes_57973": re.compile(r"(?<!\d)57,?973(?!\d)"),
}
STALE_ACTION_PATTERNS = {
    "copy18_pin": re.compile(r"(?:copy\s*[=:]\s*18|['\"]copy['\"]\s*:\s*18|\bcopy=18\b)"),
    "remux1_pin": re.compile(r"(?:remux_faststart\s*[=:]\s*1|\bremux=1\b)"),
}
NEW_TOKENS = {
    "manifest_sha": EXPECTED_MANIFEST_SHA[:8],
    "pack_digest": EXPECTED_PACK_DIGEST[:8],
    "fragment_sha": EXPECTED_FRAGMENT_SHA[:8],
    "manifest_bytes": str(EXPECTED_MANIFEST_BYTES),
    "fragment_bytes": str(EXPECTED_FRAGMENT_BYTES),
    "output_bytes": "118386369",
    "input_bytes": "484012981",
}
SCAN_PREFIXES = ("docs/", "tests/", "tools/", "scripts/", "src/", ".github/", "data/config/")
SCAN_EXACT = {
    "CMakeLists.txt", ".gitattributes", "README.md",
    "analysis/release_gaps.json", "analysis/bundle/budget_report.json",
    "analysis/bundle/bundle_lock.json", "analysis/bundle/bundle_report.json",
    "analysis/video/video_inventory.json",
}
SCAN_EXCLUDE = {
    "analysis/video/prepared_movies_manifest.json",
    "analysis/video/video_fragment.json",
    "analysis/video/video_fragment_uniform720.json",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tracked_files(repo: pathlib.Path) -> list[str]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "ls-files", "-z"], stderr=subprocess.DEVNULL
        )
        return [p for p in out.decode("utf-8").split("\0") if p]
    except Exception:
        files = []
        for p in repo.rglob("*"):
            if p.is_file() and ".git" not in p.parts:
                files.append(p.relative_to(repo).as_posix())
        return sorted(files)


def scan_files(repo: pathlib.Path) -> list[str]:
    result = []
    for rel in tracked_files(repo):
        if rel in SCAN_EXCLUDE:
            continue
        if rel.startswith("reports/") or rel.startswith("board/") or rel.startswith("seasons/"):
            continue
        if not (rel in SCAN_EXACT or rel.startswith(SCAN_PREFIXES)):
            continue
        p = repo / rel
        try:
            if p.stat().st_size > 2_500_000:
                continue
        except OSError:
            continue
        result.append(rel)
    return result


def walk_dicts(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk_dicts(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk_dicts(item)


def line_hits(repo: pathlib.Path, files: list[str], matcher) -> dict:
    hits = []
    for rel in files:
        p = repo / rel
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if matcher(line):
                snippet = line.strip()
                if len(snippet) > 240:
                    snippet = snippet[:237] + "..."
                hits.append({"file": rel, "line": n, "text": snippet})
    return {"count": len(hits), "hits": hits}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=str(pathlib.Path(__file__).resolve().parents[2]))
    ap.add_argument("--out", default=None)
    ap.add_argument("--label", default="unknown")
    args = ap.parse_args(argv)
    repo = pathlib.Path(args.repo_root).resolve()
    result: dict = {"label": args.label, "repo_root": str(repo).replace("\\", "/")}
    errors: list[str] = []

    sys.path.insert(0, str(repo / "tools" / "ps4"))
    import prepare_movies as pm  # noqa: E402
    import build_movie_pack as bmp  # noqa: E402

    manifest_path = repo / "analysis/video/prepared_movies_manifest.json"
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    frag_path = repo / "analysis/video/video_fragment.json"
    frag720_path = repo / "analysis/video/video_fragment_uniform720.json"
    frag_raw = frag_path.read_bytes()
    frag720_raw = frag720_path.read_bytes()
    frag = json.loads(frag_raw.decode("utf-8"))
    frag720 = json.loads(frag720_raw.decode("utf-8"))

    result["committed"] = {
        "manifest": {
            "bytes": len(raw), "sha256": sha256_bytes(raw),
            "crlf": raw.count(b"\r\n"), "lf": raw.count(b"\n"),
            "matches_expected": len(raw) == EXPECTED_MANIFEST_BYTES and sha256_bytes(raw) == EXPECTED_MANIFEST_SHA,
            "policy": manifest["policy"],
            "generated_utc": manifest["generated_utc"],
            "out_dir": manifest["output"]["out_dir"],
            "summary": {
                k: manifest["summary"][k] for k in (
                    "inputs", "outputs", "passed", "failed", "actions", "escalated",
                    "input_bytes", "output_bytes", "output_resolutions",
                    "output_video_profiles", "checks", "pack_digest_sha256", "wall_seconds",
                )
            },
            "tools": manifest["tools"],
            "recipe_extra_keys": {
                k: manifest["recipe"].get(k) for k in (
                    "uniform720_escalated_contract", "regenerated_from",
                )
            },
            "recomputed_pack_digest": bmp.compute_pack_digest(manifest["videos"]),
            "pack_digest_matches": bmp.compute_pack_digest(manifest["videos"]) == EXPECTED_PACK_DIGEST,
            "serializer_roundtrip_equals_committed": pm.serialize_manifest_bytes(manifest) == raw,
        },
        "video_fragment": {
            "bytes": len(frag_raw), "sha256": sha256_bytes(frag_raw),
            "matches_expected": len(frag_raw) == EXPECTED_FRAGMENT_BYTES and sha256_bytes(frag_raw) == EXPECTED_FRAGMENT_SHA,
            "source_root": frag["source_root"], "generated_utc": frag["generated_utc"],
            "entries": len(frag["entries"]),
        },
        "video_fragment_uniform720": {
            "bytes": len(frag720_raw), "sha256": sha256_bytes(frag720_raw),
            "matches_expected": len(frag720_raw) == EXPECTED_FRAGMENT_BYTES and sha256_bytes(frag720_raw) == EXPECTED_FRAGMENT_SHA,
        },
        "fragments_byte_identical": frag_raw == frag720_raw,
        "fragments_note_action_variant_lost": (
            frag_raw == frag720_raw
            and manifest["policy"] == "uniform720"
            and "uniform720 policy" in frag.get("notes", "")
        ),
    }

    logos = {}
    for idx in LOGO_IDX:
        rec = manifest["videos"][idx]
        logos[str(idx)] = {
            "filename": rec["filename"], "action": rec["action"], "e04_action": rec["e04_action"],
            "input": {k: rec["input"].get(k) for k in ("width", "height", "width", "profile", "level", "fps", "nb_frames", "duration", "sha256", "bytes")},
            "output": {k: rec["output"].get(k) for k in ("width", "height", "profile", "level", "fps", "nb_frames", "duration", "sha256", "bytes")},
            "verify": rec["verify"],
        }
    result["logos"] = logos

    # Derived fragment must equal the committed fragment (parsed and bytes).
    doc = bmp.build_fragment_doc(manifest, manifest["output"]["out_dir"], frag["generated_utc"])
    derived_bytes = json.dumps(doc, indent=2, ensure_ascii=True).encode("utf-8") + b"\n"
    result["fragment_derivation"] = {
        "parsed_equal": doc == frag,
        "bytes_equal_lf": derived_bytes == frag_raw,
        "validate_errors": bmp.validate_fragment_doc(frag, manifest, None, check_payloads=False),
    }

    # Reproduce canonical manifest from its own records with canonical tool/wall/utc,
    # then prove sensitivity to wall_seconds and out_dir.
    src_path = repo / "analysis/video/extracted_manifest.json"
    src_sha = sha256_file(src_path)
    src_manifest = json.loads(src_path.read_text(encoding="utf-8"))
    orig_tv, orig_sha = pm.tool_version, pm.sha256_file

    def patch_tools_canonical():
        pm.tool_version = lambda p: manifest["tools"]["ffmpeg"] if "ffmpeg" in str(p) else manifest["tools"]["ffprobe"]
        pm.sha256_file = lambda p, *a, **k: manifest["tools"]["ffmpeg_sha256"] if "ffmpeg" in str(p) else manifest["tools"]["ffprobe_sha256"]

    def rebuild(wall, out_dir, generated_utc=manifest["generated_utc"]):
        patch_tools_canonical()
        try:
            d = pm.build_manifest(
                src_path, src_sha, src_manifest, "uniform720", pathlib.Path(out_dir),
                "ffmpeg", "ffprobe", 1, copy.deepcopy(manifest["videos"]), wall, generated_utc,
            )
            b = pm.serialize_manifest_bytes(d)
            return {"bytes": len(b), "sha256": sha256_bytes(b)}
        finally:
            pm.tool_version, pm.sha256_file = orig_tv, orig_sha

    rebuilt = rebuild(manifest["summary"]["wall_seconds"], manifest["output"]["out_dir"])
    result["build_manifest_reconstruction"] = {
        "with_canonical_wall_tools_utc_outdir": rebuilt,
        "exact_match": rebuilt["sha256"] == EXPECTED_MANIFEST_SHA and rebuilt["bytes"] == EXPECTED_MANIFEST_BYTES,
        "wall_15_0_sha256": rebuild(15.0, manifest["output"]["out_dir"])["sha256"],
        "out_dir_video_prepared_sha256": rebuild(manifest["summary"]["wall_seconds"], "C:/dgps4-cache/analysis/video_prepared")["sha256"],
        "generated_utc_changed_sha256": rebuild(manifest["summary"]["wall_seconds"], manifest["output"]["out_dir"], "2027-01-01T00:00:00Z")["sha256"],
    }

    default_out_dir = pm.DEFAULT_OUT_DIR.as_posix()
    pa = pm.parse_args([])
    ba = bmp.parse_args([])
    pure_posix_label = (pathlib.PurePosixPath(r"C:\dgps4-cache") / "analysis" / "video_prepared_720").as_posix()
    result["determinism_gaps"] = {
        "prepare_movies_DEFAULT_OUT_DIR": default_out_dir,
        "canonical_manifest_out_dir": manifest["output"]["out_dir"],
        "default_out_dir_matches_canonical": default_out_dir == manifest["output"]["out_dir"],
        "prepare_movies_cli_defaults": {
            "policy": pa.policy, "out_dir": pathlib.Path(pa.out_dir).as_posix(),
            "output_manifest_equals_tracked": pathlib.Path(pa.output_manifest).resolve() == manifest_path.resolve(),
        },
        "build_movie_pack_cli_defaults": {
            "policy": ba.policy, "out_dir": pathlib.Path(ba.out_dir).as_posix(),
            "manifest_equals_tracked": pathlib.Path(ba.manifest).resolve() == manifest_path.resolve(),
        },
        "pure_posix_default_cache_label": pure_posix_label,
        "pure_posix_label_has_backslash": "\\" in pure_posix_label,
        "build_movie_pack_out_dir_rule_rejects_backslash": '\\' in pure_posix_label and "\\\\" in (repo / "tools/ps4/build_movie_pack.py").read_text(encoding="utf-8"),
        "wall_seconds_embedded_and_measured": manifest["summary"]["wall_seconds"],
        "tools_embedded_host_specific_fields": list(manifest["tools"].keys()),
        "note": "--generated-utc pins only generated_utc; wall_seconds, tool version strings/sha256, Python version, and resolved out_dir remain host/run-dependent; prepare_movies defaults to action policy + video_prepared while build_movie_pack defaults to uniform720 + video_prepared_720",
    }

    # verify-only / validate_prepared_manifest hazard when the canonical manifest is staged in movies/
    with tempfile.TemporaryDirectory(prefix="dg_fix09_a54_") as tmp:
        tmp_path = pathlib.Path(tmp)
        ff = tmp_path / "ffmpeg.bin"
        fp = tmp_path / "ffprobe.bin"
        ff.write_bytes(b"a54 ffmpeg placeholder")
        fp.write_bytes(b"a54 ffprobe placeholder")
        outdir = tmp_path / "out"
        (outdir / "movies").mkdir(parents=True)
        doc_base = copy.deepcopy(manifest)
        doc_base["tools"]["ffmpeg_sha256"] = sha256_file(ff)
        doc_base["tools"]["ffprobe_sha256"] = sha256_file(fp)
        clean_errs = bmp.validate_prepared_manifest(doc_base, src_path, "uniform720", str(ff), str(fp), outdir)
        (outdir / "movies" / "prepared_movies_manifest.json").write_bytes(raw)
        staged_errs = bmp.validate_prepared_manifest(doc_base, src_path, "uniform720", str(ff), str(fp), outdir)
        result["staged_layout_validation"] = {
            "empty_movies_dir_errors": clean_errs,
            "movies_with_prepared_manifest_errors": staged_errs,
            "rejects_staged_manifest": any("unexpected files" in e for e in staged_errs),
        }

    # release_gaps artifact pins vs files on disk
    release_gaps = json.loads((repo / "analysis/release_gaps.json").read_text(encoding="utf-8"))
    pin_checks = []
    for entry in release_gaps.get("artifacts", []):
        rel = entry.get("path")
        if not isinstance(rel, str):
            continue
        p = repo / rel
        if p.is_file():
            b = p.read_bytes()
            pin_checks.append({
                "path": rel, "pinned_bytes": entry.get("bytes"), "actual_bytes": len(b),
                "pinned_sha256": entry.get("sha256"), "actual_sha256": sha256_bytes(b),
                "ok": entry.get("bytes") == len(b) and entry.get("sha256") == sha256_bytes(b),
            })
    result["release_gaps_artifact_pins"] = {
        "checked": len(pin_checks),
        "mismatches": [x for x in pin_checks if not x["ok"]],
    }

    # Committed x12 bundle metadata still pins the pre-canonical uniform720 fragment (60170 / 7feb5f94).
    target_frag = "analysis/video/video_fragment_uniform720.json"
    bundle_drift = {}
    for rel in (
        "analysis/bundle/bundle_lock.json",
        "analysis/bundle/budget_report.json",
        "analysis/bundle/bundle_report.json",
    ):
        doc_json = json.loads((repo / rel).read_text(encoding="utf-8"))
        matches = []
        for obj in walk_dicts(doc_json):
            if obj.get("fragment") == target_frag:
                matches.append({k: obj.get(k) for k in ("id", "fragment", "bytes", "fragment_bytes", "sha256", "fragment_sha256") if k in obj})
        bundle_drift[rel] = {
            "records": matches,
            "actual": {"bytes": len(frag_raw), "sha256": sha256_bytes(frag_raw)},
            "stale": any(
                (m.get("sha256") or m.get("fragment_sha256") or m.get("fragment_sha256")) != sha256_bytes(frag_raw)
                or (m.get("bytes") or m.get("fragment_bytes")) != len(frag_raw)
                for m in matches
            ) or not matches,
        }
    result["bundle_metadata_fragment_drift"] = bundle_drift

    # Action vs uniform720 fragment collision: both tracked registry files are byte-identical and uniform720.
    result["fragment_variant_collision"] = {
        "video_fragment_sha256": sha256_bytes(frag_raw),
        "video_fragment_uniform720_sha256": sha256_bytes(frag720_raw),
        "byte_identical": frag_raw == frag720_raw,
        "video_fragment_notes_uniform720": "uniform720 policy" in frag.get("notes", ""),
        "build_game_bundle_action_variant_fragment": "analysis/video/video_fragment.json",
        "impact": "build_game_bundle.py --video-variant action (default) resolves x10 to analysis/video/video_fragment.json, which now contains uniform720 content identical to the uniform720 variant; docs/tests/bundle metadata that describe an action (1080p/copy/remux) variant are stale.",
    }

    # Single-layout packaging backport gaps still present on the owner commit.
    pkg_text = (repo / "scripts/ps4/package_full.py").read_text(encoding="utf-8")
    ci_text = (repo / ".github/workflows/windows-rdp.yml").read_text(encoding="utf-8")
    full_pkg_sh = (repo / "scripts/ps4/ci/build-ps4-full-package.sh").read_text(encoding="utf-8")
    result["single_layout_packaging_gaps"] = {
        "package_full_assets_video_doc_lines": [i for i, l in enumerate(pkg_text.splitlines(), 1) if "assets/video" in l],
        "package_full_has_extra_file_list": "--extra-file-list" in pkg_text,
        "package_full_has_prepared_manifest_staging": "prepared_movies_manifest" in pkg_text,
        "build_ps4_full_package_has_extra_file_list": "--extra-file-list" in full_pkg_sh,
        "workflow_has_extra_file_list": "--extra-file-list" in ci_text,
        "note": "agent-1/fix09 @28aa3efd has not yet changed packaging/runtime/CI layout; agent-22 H3 backport notes apply.",
    }

    # Stale/new token scan over active (non-report) files.
    files = scan_files(repo)
    result["scan"] = {"files_scanned": len(files), "old_tokens": {}, "old_sizes": {}, "stale_action_pins": {}, "new_tokens": {}}
    for name, tok in OLD_TOKENS.items():
        result["scan"]["old_tokens"][name] = line_hits(repo, files, lambda line, t=tok: t in line)
    for name, rx in OLD_SIZE_PATTERNS.items():
        result["scan"]["old_sizes"][name] = line_hits(repo, files, lambda line, r=rx: bool(r.search(line)))
    for name, rx in STALE_ACTION_PATTERNS.items():
        result["scan"]["stale_action_pins"][name] = line_hits(repo, files, lambda line, r=rx: bool(r.search(line)))
    for name, tok in NEW_TOKENS.items():
        hits = line_hits(repo, files, lambda line, t=tok: t in line)
        result["scan"]["new_tokens"][name] = {"count": hits["count"], "files": sorted({h["file"] for h in hits["hits"]})}

    # gitattributes result for the manifest if git is available
    try:
        attrs = subprocess.check_output(
            ["git", "-C", str(repo), "check-attr", "text", "eol", "--", "analysis/video/prepared_movies_manifest.json"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8").strip().splitlines()
        result["gitattributes"] = attrs
    except Exception as exc:
        result["gitattributes"] = [f"unavailable: {exc}"]

    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        pathlib.Path(args.out).write_bytes(text.encode("utf-8"))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
