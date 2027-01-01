#!/usr/bin/env python3
"""H4 independent provenance audit for fix11 (helper agent-6).

Reads only git objects from the repository, optional canonical artifacts
(ELF / extracted PKG tree), and emits one JSON evidence document. No files in
the repository are modified.

Sections:
  A. source_pin      lineage + RuntimeEngine presence across declared/tag/main/owner
  B. elf_wiring      symbols/strings of canonical ELF vs tag ELF
  C. lock_audit      committed packaging lock vs git blobs and canonical PKG tree
  D. host_paths      host-path tokens in staged payloads, lock, build scripts, uroot

Usage example (see reports/helpers/fix11-agent-6.md for exact invocation):
  python tools/ps4/fix11/agent6/h4_audit.py \
    --repo <checkout> --ref origin/agent-5/fix11 \
    --canonical-root <extracted uroot> \
    --canonical-elf <elf_a1b86d9f.elf> --tag-elf <elf_cbf7fdd3.elf> \
    --out reports/evidence/fix11/agent6/h4_audit.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

EXPECTED = {
    "declared_elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "tag_elf_sha256": "cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca",
    "canonical_eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    # lock blob at origin/agent-5/fix11 commit 34698075 (90,327 B)
    "lock_sha256": "57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70",
}

# Drive-letter host paths only when not preceded by an identifier character, so
# URL schemes such as https:// (s:/) do not count as local host paths.
HOST_PATTERNS = {
    "drive": re.compile(rb"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]"),
    "home_runner": re.compile(rb"/home/runner"),
    "dgps4_host": re.compile(rb"dgps4-a\d+"),
    "pafuhana": re.compile(rb"pafuhana"),
}

KEY_FILES = [
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/runtime_engine.h",
    "src/ps4_app/ps4_entry.cpp",
    "tests/ps4_app/test_runtime_engine.cpp",
    "analysis/packaging/release_inputs.lock.json",
    "analysis/packaging/shaders/gnm/shader-manifest.json",
    "analysis/packaging/shaders/gnm/dg_scene3d.vert.sb",
    "analysis/packaging/shaders/gnm/dg_scene3d.frag.sb",
    "src/render/ps4/shaders/dg_scene3d.vert.glsl",
    "src/render/ps4/shaders/dg_scene3d.frag.glsl",
    "reports/evidence/p92/shader-manifest.json",
    "scripts/ps4/packaging_lock.py",
    "analysis/video/prepared_movies_manifest.json",
]


def run(cmd: list[str], cwd: Path | None = None, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, check=check)


def git_ok(repo: Path, *args: str) -> bool:
    return run(["git", "-C", str(repo), *args]).returncode == 0


def git_out(repo: Path, *args: str) -> str:
    p = run(["git", "-C", str(repo), *args])
    return p.stdout.decode("utf-8", "replace").strip()


def rev(repo: Path, ref: str) -> str | None:
    p = run(["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"])
    if p.returncode != 0:
        return None
    return p.stdout.decode().strip()


def tree_paths(repo: Path, ref: str) -> dict[str, tuple[str, int, str]]:
    out: dict[str, tuple[str, int, str]] = {}
    p = run(["git", "-C", str(repo), "ls-tree", "-r", "-l", "-z", ref])
    for rec in p.stdout.split(b"\0"):
        if not rec:
            continue
        meta, _, path = rec.partition(b"\t")
        parts = meta.decode().split()
        if len(parts) < 4 or parts[1] != "blob":
            continue
        oid, size = parts[2], int(parts[3])
        out[path.decode("utf-8", "replace")] = (oid, size, parts[0])
    return out


def read_blobs(repo: Path, ref: str, paths: list[str]) -> dict[str, bytes]:
    """Batch-read blobs via `git cat-file --batch` (missing paths omitted)."""
    result: dict[str, bytes] = {}
    if not paths:
        return result
    # subprocess.run(input=...) uses communicate(), so large stdin/stdout cannot
    # deadlock on pipe-buffer limits (naive write-all-then-read does).
    payload = "".join(f"{ref}:{p}\n" for p in paths).encode("utf-8")
    proc = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input=payload, capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git cat-file --batch failed rc={proc.returncode}: {proc.stderr[:200]!r}")
    out = proc.stdout
    pos = 0
    for p in paths:
        nl = out.find(b"\n", pos)
        if nl < 0:
            break
        header = out[pos:nl].decode("utf-8", "replace")
        pos = nl + 1
        if header.endswith(" missing") or not header:
            continue
        hparts = header.split()
        if len(hparts) < 3 or hparts[1] != "blob":
            continue
        size = int(hparts[2])
        result[p] = out[pos:pos + size]
        pos += size + 1  # trailing newline
    return result


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unique(seq):
    seen = set()
    out = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# ---------------------------------------------------------------------------
# A. source pin
# ---------------------------------------------------------------------------
def audit_source_pin(repo: Path, refs: dict[str, str]) -> dict[str, Any]:
    shas = {name: rev(repo, ref) for name, ref in refs.items()}
    present = {k: v for k, v in shas.items() if v}
    names = [n for n in refs if n in present]
    ancestry: dict[str, dict[str, bool]] = {}
    for a in names:
        row = {}
        for b in names:
            if a == b:
                row[b] = True
            else:
                row[b] = git_ok(repo, "merge-base", "--is-ancestor", present[a], present[b])
        ancestry[a] = row

    trees = {n: tree_paths(repo, present[n]) for n in names}
    files: dict[str, dict[str, Any]] = {}
    for n in names:
        t = trees[n]
        entry: dict[str, Any] = {"commit": present[n], "tree_file_count": len(t)}
        for f in KEY_FILES:
            entry[f] = f in t
        entry["runtime_engine_files"] = sorted(
            p for p in t
            if "runtime_engine" in p.lower() and p.startswith(("src/", "tests/"))
        )
        entry["shader_sources"] = sorted(
            p for p in t if p.startswith("src/render/ps4/shaders/") and p.endswith(".glsl")
        )
        # RuntimeEngine references across src/ + tests/ (+ CMake files)
        p = run(["git", "-C", str(repo), "grep", "-I", "-c", "RuntimeEngine", present[n], "--", "src", "tests", "CMakeLists.txt"])
        refs_by_file: dict[str, int] = {}
        total = 0
        for line in p.stdout.decode("utf-8", "replace").splitlines():
            if ":" not in line:
                continue
            # format: <ref>:<path>:<count>
            parts = line.split(":", 2)
            if len(parts) != 3:
                continue
            try:
                c = int(parts[2])
            except ValueError:
                continue
            refs_by_file[parts[1]] = c
            total += c
        entry["runtime_engine_ref_files"] = len(refs_by_file)
        entry["runtime_engine_ref_lines"] = total
        entry["runtime_engine_ref_files_sample"] = sorted(refs_by_file)[:25]
        # ps4_entry wiring
        entry["ps4_entry_has_runtime_engine_include"] = False
        entry["ps4_entry_constructs_runtime_engine"] = False
        if "src/ps4_app/ps4_entry.cpp" in t:
            src = read_blobs(repo, present[n], ["src/ps4_app/ps4_entry.cpp"]).get("src/ps4_app/ps4_entry.cpp", b"")
            entry["ps4_entry_bytes"] = len(src)
            entry["ps4_entry_sha256"] = sha256_bytes(src)
            entry["ps4_entry_has_runtime_engine_include"] = b'#include "ps4_app/runtime_engine.h"' in src
            entry["ps4_entry_constructs_runtime_engine"] = b"dg::ps4app::RuntimeEngine engine(" in src
        # CMake wiring
        cm = read_blobs(repo, present[n], ["src/ps4_app/CMakeLists.txt", "tests/ps4_app/CMakeLists.txt"])
        cm_txt = b"\n".join(cm.values())
        entry["cmake_mentions_runtime_engine"] = b"runtime_engine.cpp" in cm_txt
        entry["cmake_mentions_test_runtime_engine"] = b"test_runtime_engine" in cm_txt
        files[n] = entry

    return {"refs": refs, "commits": shas, "ancestry": ancestry, "ref_details": files}


# ---------------------------------------------------------------------------
# B. ELF wiring
# ---------------------------------------------------------------------------
def scan_elf(path: Path, nm: str | None) -> dict[str, Any]:
    data = path.read_bytes()
    out: dict[str, Any] = {
        "path": str(path),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "magic": data[:4].hex(),
    }
    tokens = [
        "RuntimeEngine", "RuntimeStateTelemetry", "D04RenderSink", "runtime_engine",
        "ps4_entry", "runFullFlow", "openSearch", "beginNewGame", "attachTelemetry",
        "RuntimeEntryFlow", "native_search_speed", "save_load", "initialize",
    ]
    out["ascii_token_counts"] = {t: data.count(t.encode()) for t in tokens}
    # Host-path tokens are counted inside printable ASCII strings only; raw-byte
    # regex matches inside x86 code (e.g. opcode bytes "...F:\\...") are noise.
    runs = re.findall(rb"[\x20-\x7e]{4,}", data)
    str_counts = {k: 0 for k in HOST_PATTERNS}
    host_strings: list[str] = []
    for r in runs:
        st = token_stats(r)
        for k, v in st.items():
            str_counts[k] += v
        if any(st.values()):
            s = r.decode("latin1")
            if s not in host_strings:
                host_strings.append(s[:220])
    out["elf_host_path_tokens"] = str_counts
    out["host_path_strings"] = host_strings[:12]
    out["host_path_string_count"] = len(host_strings)
    if nm:
        p = run([nm, "-C", str(path)])
        lines = [l for l in p.stdout.decode("utf-8", "replace").splitlines() if l.strip()]
        sym_names = []
        for line in lines:
            parts = line.split()
            if len(parts) >= 3:
                sym_names.append(" ".join(parts[2:]))
            elif len(parts) == 2:
                sym_names.append(parts[1])
        out["nm_rc"] = p.returncode
        out["nm_symbol_count"] = len(sym_names)
        re_syms = [s for s in sym_names if "RuntimeEngine" in s]
        out["runtime_engine_symbol_count"] = len(re_syms)
        out["runtime_engine_symbols_sample"] = re_syms[:40]
        out["telemetry_symbol_count"] = sum(1 for s in sym_names if "RuntimeStateTelemetry" in s)
        out["native_search_symbols"] = [s for s in sym_names if "native_search" in s]
        out["ps4_entry_symbols"] = [s for s in sym_names if "ps4_entry" in s or "ps4app" in s][:25]
    return out


def audit_elf(canonical: Path | None, tag: Path | None, nm: str | None) -> dict[str, Any]:
    res: dict[str, Any] = {"expected": EXPECTED}
    if canonical and canonical.is_file():
        res["canonical"] = scan_elf(canonical, nm)
        res["canonical_matches_expected_sha"] = res["canonical"]["sha256"] == EXPECTED["declared_elf_sha256"]
    if tag and tag.is_file():
        res["tag"] = scan_elf(tag, nm)
        res["tag_matches_expected_sha"] = res["tag"]["sha256"] == EXPECTED["tag_elf_sha256"]
    if "canonical" in res and "tag" in res:
        c, t = res["canonical"], res["tag"]
        res["comparison"] = {
            "bytes_ratio": round(c["bytes"] / t["bytes"], 4),
            "canonical_runtime_engine_symbols": c.get("runtime_engine_symbol_count", 0),
            "tag_runtime_engine_symbols": t.get("runtime_engine_symbol_count", 0),
            "canonical_RuntimeEngine_strings": c["ascii_token_counts"]["RuntimeEngine"],
            "tag_RuntimeEngine_strings": t["ascii_token_counts"]["RuntimeEngine"],
            "canonical_RuntimeStateTelemetry_strings": c["ascii_token_counts"]["RuntimeStateTelemetry"],
            "tag_RuntimeStateTelemetry_strings": t["ascii_token_counts"]["RuntimeStateTelemetry"],
            "canonical_host_path_tokens": c["elf_host_path_tokens"],
            "tag_host_path_tokens": t["elf_host_path_tokens"],
        }
    return res


# ---------------------------------------------------------------------------
# C. lock audit
# ---------------------------------------------------------------------------
def strip_source(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: strip_source(v) for k, v in obj.items() if k != "source"}
    if isinstance(obj, list):
        return [strip_source(v) for v in obj]
    return obj


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def leaf_diff_paths(a: Any, b: Any, prefix: str = "", limit: int = 30) -> list[dict[str, Any]]:
    """List leaf paths where two JSON values differ (bounded, for evidence)."""
    out: list[dict[str, Any]] = []

    def walk(x: Any, y: Any, p: str) -> None:
        if len(out) >= limit:
            return
        if type(x) is not type(y):
            out.append({"path": p or "$", "canonical": x, "lock": y})
            return
        if isinstance(x, dict):
            for k in sorted(set(x) | set(y)):
                if k == "source":
                    continue
                if k not in x or k not in y:
                    out.append({"path": f"{p}.{k}" if p else k, "canonical": x.get(k), "lock": y.get(k)})
                else:
                    walk(x[k], y[k], f"{p}.{k}" if p else k)
        elif isinstance(x, list):
            if len(x) != len(y):
                out.append({"path": p + ".length", "canonical": len(x), "lock": len(y)})
            for i, (xi, yi) in enumerate(zip(x, y)):
                walk(xi, yi, f"{p}[{i}]")
        elif x != y:
            out.append({"path": p or "$", "canonical": x, "lock": y})

    walk(a, b, prefix)
    return out


def audit_lock(repo: Path, ref: str, lock_bytes: bytes, lock: dict, canonical_root: Path | None) -> dict[str, Any]:
    res: dict[str, Any] = {
        "lock_sha256": sha256_bytes(lock_bytes),
        "lock_bytes": len(lock_bytes),
        "expected_lock_sha256": EXPECTED["lock_sha256"],
        "lock_sha_matches_expected": sha256_bytes(lock_bytes) == EXPECTED["lock_sha256"],
        "schema": lock.get("schema"),
        "generator": lock.get("generator"),
        "generated_utc": lock.get("generated_utc"),
        "counts": lock.get("counts"),
        "totals": lock.get("totals"),
        "legacy_tsv_rows": lock.get("legacy_tsv_rows"),
        "prepared_movies_manifest": lock.get("prepared_movies_manifest"),
        "shaders_summary": {
            k: lock.get("shaders", {}).get(k)
            for k in ("dir", "manifest", "manifest_bytes", "manifest_sha256")
        },
    }
    extras = lock.get("extras") or []
    repo_entries = [e for e in extras if e.get("origin") == "repo"]
    repo_blobs = read_blobs(repo, ref, sorted({e["path"] for e in repo_entries}))
    repo_mismatch = []
    repo_missing = []
    for e in repo_entries:
        b = repo_blobs.get(e["path"])
        if b is None:
            repo_missing.append(e["path"])
            continue
        if len(b) != e["bytes"] or sha256_bytes(b) != e["sha256"]:
            repo_mismatch.append({"path": e["path"], "stage_path": e["stage_path"], "bytes": len(b), "lock_bytes": e["bytes"],
                                  "sha256": sha256_bytes(b), "lock_sha256": e["sha256"]})
    res["repo_entries"] = {"count": len(repo_entries), "missing": repo_missing, "mismatch": repo_mismatch,
                           "all_match_git_blobs": not repo_missing and not repo_mismatch}
    # shader entries against git blobs + manifest
    sh = lock.get("shaders") or {}
    s_entries = sh.get("entries") or []
    s_blobs = read_blobs(repo, ref, sorted({e["repo_path"] for e in s_entries} | {sh.get("manifest", "")}))
    shader_mismatch = []
    for e in s_entries:
        b = s_blobs.get(e["repo_path"], b"")
        if len(b) != e["bytes"] or sha256_bytes(b) != e["sha256"]:
            shader_mismatch.append(e["name"])
    man_bytes = s_blobs.get(sh.get("manifest", ""), b"")
    man_ok = bool(man_bytes) and sha256_bytes(man_bytes) == sh.get("manifest_sha256") and len(man_bytes) == sh.get("manifest_bytes")
    man_json = json.loads(man_bytes) if man_ok else {}
    man_entries = {str(x.get("file")): x for x in man_json.get("shaders", [])} if man_json else {}
    man_mismatch = []
    for e in s_entries:
        m = man_entries.get(e["name"])
        if not m or m.get("sha256") != e["sha256"] or m.get("size") != e["bytes"]:
            man_mismatch.append(e["name"])
    res["shader_entries"] = {
        "count": len(s_entries),
        "repo_mismatch": shader_mismatch,
        "manifest_sha_matches_git": man_ok,
        "manifest_entry_mismatch": man_mismatch,
        "manifest_entry_count": len(man_entries),
    }
    prep = lock.get("prepared_movies_manifest") or {}
    pb = repo_blobs.get(prep.get("repo_path", ""), b"")
    res["prepared_manifest_git"] = {
        "bytes": len(pb),
        "sha256": sha256_bytes(pb) if pb else None,
        "matches_lock": bool(pb) and len(pb) == prep.get("bytes") and sha256_bytes(pb) == prep.get("sha256"),
    }
    # duplicate stage paths?
    stages = [e["stage_path"] for e in extras] + [e["stage_path"] for e in s_entries]
    res["stage_path_counts"] = {"total": len(stages), "unique": len(set(stages))}

    if canonical_root and canonical_root.is_dir():
        canon: dict[str, Any] = {"root": str(canonical_root)}
        by_origin: dict[str, dict[str, int]] = {}
        diffs: list[dict[str, Any]] = []
        missing = []
        for e in extras:
            org = e["origin"]
            d = by_origin.setdefault(org, {"match": 0, "diff": 0, "missing": 0})
            p = canonical_root / Path(*e["stage_path"].split("/"))
            if not p.is_file():
                d["missing"] += 1
                missing.append(e["stage_path"])
                continue
            b = p.read_bytes()
            if len(b) == e["bytes"] and sha256_bytes(b) == e["sha256"]:
                d["match"] += 1
                continue
            d["diff"] += 1
            rec: dict[str, Any] = {
                "origin": org, "stage_path": e["stage_path"], "repo_path": e["path"],
                "lock_bytes": e["bytes"], "canonical_bytes": len(b),
                "lock_sha256": e["sha256"], "canonical_sha256": sha256_bytes(b),
            }
            if e["stage_path"].endswith(".json") and b[:1] in (b"{", b"["):
                try:
                    lj = json.loads(read_blobs(repo, ref, [e["path"]])[e["path"]].decode("utf-8"))
                    cj = json.loads(b.decode("utf-8"))
                    rec["equal_ignoring_source"] = canonical_json(strip_source(lj)) == canonical_json(strip_source(cj))
                    rec["differing_top_level_keys_ignoring_source"] = sorted(
                        k for k in (set(lj) | set(cj)) if k != "source" and lj.get(k) != cj.get(k)
                    ) if isinstance(lj, dict) and isinstance(cj, dict) else None
                    rec["source_lock"] = lj.get("source") if isinstance(lj, dict) else None
                    rec["source_canonical"] = cj.get("source") if isinstance(cj, dict) else None
                    rec["leaf_diffs_ignoring_source"] = leaf_diff_paths(cj, lj)
                except Exception as exc:  # noqa: BLE001
                    rec["json_error"] = str(exc)
            diffs.append(rec)
        canon["extras_vs_canonical"] = {"by_origin": by_origin, "diff_count": len(diffs),
                                         "missing": missing, "diffs": diffs,
                                         "diff_equal_ignoring_source": sum(1 for d in diffs if d.get("equal_ignoring_source"))}
        sh_canon = {}
        for e in s_entries:
            p = canonical_root / Path(*e["stage_path"].split("/"))
            ok = p.is_file() and len(p.read_bytes()) == e["bytes"] and sha256_bytes(p.read_bytes()) == e["sha256"]
            sh_canon[e["name"]] = ok
        canon["shaders_vs_canonical"] = sh_canon
        # bundle assets/video mirror vs lock bundle entries (cross-check)
        bundle_entries = {e["path"]: e for e in extras if e["origin"] == "bundle"}
        mirror_ok = 0
        mirror_bad = []
        for rel, e in bundle_entries.items():
            # lock path video/movie_XX.mp4 is staged under movies/ and mirrored by bundle under assets/video/
            mp = canonical_root / "assets" / Path(*rel.split("/"))
            if mp.is_file() and sha256_bytes(mp.read_bytes()) == e["sha256"] and mp.stat().st_size == e["bytes"]:
                mirror_ok += 1
            else:
                mirror_bad.append(rel)
        canon["bundle_assets_video_mirror"] = {"checked": len(bundle_entries), "match": mirror_ok, "bad": mirror_bad}
        # coverage: every file under canonical root is classified
        lock_stage = set(stages)
        all_files = sorted(
            os.path.relpath(os.path.join(dp, f), canonical_root).replace(os.sep, "/")
            for dp, _, fns in os.walk(canonical_root) for f in fns
        )
        uncovered = []
        for f in all_files:
            if f in lock_stage:
                continue
            if f in ("eboot.bin",):
                continue
            if f.startswith(("sce_module/", "sce_sys/")):
                continue
            if f == "assets/manifest.json" or f.startswith("assets/packs/"):
                continue  # pinned transitively via committed analysis/bundle_v2 reference
            if f.startswith("assets/video/") and f[len("assets/"):] in bundle_entries:
                continue  # bundle mirror of a lock-pinned movie
            uncovered.append(f)
        canon["canonical_file_count"] = len(all_files)
        canon["canonical_uncovered_by_lock_or_bundle"] = uncovered
        # reference metadata pins bundle manifest/packs
        ref_blobs = read_blobs(repo, ref, ["analysis/bundle_v2/reference.json", "analysis/bundle_v2/manifest.json", "analysis/bundle_v2/sha256_index.json"])
        ref_json = json.loads(ref_blobs.get("analysis/bundle_v2/reference.json", b"{}") or b"{}")
        man_b = ref_blobs.get("analysis/bundle_v2/manifest.json", b"")
        uroot_man = canonical_root / "assets" / "manifest.json"
        canon["bundle_reference"] = {
            "reference_json": ref_json,
            "repo_manifest_bytes": len(man_b),
            "repo_manifest_sha256": sha256_bytes(man_b) if man_b else None,
            "uroot_manifest_sha256": sha256_bytes(uroot_man.read_bytes()) if uroot_man.is_file() else None,
            "manifest_matches": bool(man_b) and uroot_man.is_file() and uroot_man.read_bytes() == man_b,
        }
        res["canonical_comparison"] = canon
    return res


# ---------------------------------------------------------------------------
# D. host paths
# ---------------------------------------------------------------------------
def token_stats(data: bytes) -> dict[str, int]:
    return {k: len(pat.findall(data)) for k, pat in HOST_PATTERNS.items()}


def host_occurrences(stats: dict[str, int]) -> int:
    return stats.get("drive", 0) + stats.get("home_runner", 0)


def sample_lines(data: bytes, max_lines: int = 3) -> list[str]:
    out = []
    for m in HOST_PATTERNS["drive"].finditer(data):
        start = data.rfind(b"\n", 0, m.start()) + 1
        end = data.find(b"\n", m.start())
        if end < 0:
            end = len(data)
        line = data[start:end].decode("utf-8", "replace").strip()
        if len(line) > 220:
            line = line[:217] + "..."
        if line not in out:
            out.append(line)
        if len(out) >= max_lines:
            break
    return out


def is_text(data: bytes) -> bool:
    return b"\x00" not in data[:65536]


def scan_tree_text(root: Path) -> dict[str, Any]:
    text_hits = []
    binary_hits = []
    total_text_tokens = 0
    for dp, _, fns in os.walk(root):
        for f in fns:
            p = Path(dp) / f
            rel = p.relative_to(root).as_posix()
            b = p.read_bytes()
            st = token_stats(b)
            occ = host_occurrences(st)
            if not any(st.values()):
                continue
            rec = {"path": rel, "bytes": len(b), "tokens": st, "host_path_occurrences": occ}
            if is_text(b):
                rec["samples"] = sample_lines(b)
                text_hits.append(rec)
                total_text_tokens += occ
            else:
                binary_hits.append(rec)
    text_hits.sort(key=lambda r: (-r["host_path_occurrences"], r["path"]))
    return {
        "root": str(root),
        "text_payload_count": len(text_hits),
        "text_host_path_occurrences": total_text_tokens,
        "text_payloads": text_hits,
        "binary_payload_count": len(binary_hits),
        "binary_payloads": binary_hits,
    }


def audit_host_paths(repo: Path, ref: str, lock: dict, lock_bytes: bytes,
                     canonical_root: Path | None) -> dict[str, Any]:
    res: dict[str, Any] = {}
    ref_blobs = read_blobs(repo, ref, [
        "scripts/ps4/packaging_lock.py", "scripts/ps4/package_full.py",
        "scripts/ps4/ci/build-ps4-full-package.sh", "scripts/ps4/ci/write_reproduce.py",
    ])
    res["scripts"] = {}
    for p, b in ref_blobs.items():
        st = token_stats(b)
        res["scripts"][p] = {"bytes": len(b), "sha256": sha256_bytes(b), "tokens": st,
                             "host_path_occurrences": host_occurrences(st)}
    st = token_stats(lock_bytes)
    res["lock_json"] = {"sha256": sha256_bytes(lock_bytes), "tokens": st,
                        "host_path_occurrences": host_occurrences(st)}

    # staged repo-origin payloads (the files the lock copies into the package)
    extras = lock.get("extras") or []
    repo_entries = [e for e in extras if e.get("origin") == "repo"]
    blobs = read_blobs(repo, ref, sorted({e["path"] for e in repo_entries}))
    staged_hits = []
    for e in repo_entries:
        b = blobs.get(e["path"], b"")
        st = token_stats(b)
        occ = host_occurrences(st)
        if any(st.values()):
            staged_hits.append({
                "path": e["path"], "stage_path": e["stage_path"], "bytes": e["bytes"],
                "tokens": st, "host_path_occurrences": occ,
                "text": is_text(b), "samples": sample_lines(b),
            })
    staged_hits.sort(key=lambda r: (-r["host_path_occurrences"], r["stage_path"]))
    res["lock_repo_staged_host_paths"] = {
        "payloads": len(staged_hits),
        "host_path_occurrences": sum(r["host_path_occurrences"] for r in staged_hits),
        "entries": staged_hits,
    }
    # shader-manifest.json + shader binaries are tiny binaries; manifest is text
    sh_entries = (lock.get("shaders") or {}).get("entries") or []
    sh_blobs = read_blobs(repo, ref, sorted({e["repo_path"] for e in sh_entries}
                                             | {(lock.get("shaders") or {}).get("manifest", "")}))
    sh_scan = []
    for p, b in sh_blobs.items():
        st = token_stats(b)
        if any(st.values()):
            sh_scan.append({"path": p, "tokens": st, "host_path_occurrences": host_occurrences(st)})
    res["lock_shader_host_paths"] = sh_scan
    # all tracked files under analysis/, data/, assets/prepared, movies/prepared (repo-side scan)
    tree = tree_paths(repo, ref)
    scan_paths = sorted(p for p in tree if p.startswith(("analysis/", "data/")) or p in (
        "assets/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"))
    tracked_blobs = read_blobs(repo, ref, scan_paths)
    tracked_text_hits = []
    for p, b in tracked_blobs.items():
        st = token_stats(b)
        occ = host_occurrences(st)
        if any(st.values()) and is_text(b):
            tracked_text_hits.append({"path": p, "bytes": len(b), "tokens": st,
                                      "host_path_occurrences": occ, "samples": sample_lines(b, 1)})
    tracked_text_hits.sort(key=lambda r: (-r["host_path_occurrences"], r["path"]))
    res["tracked_tree_host_paths"] = {
        "files_scanned": len(tracked_blobs),
        "text_payloads": len(tracked_text_hits),
        "text_host_path_occurrences": sum(r["host_path_occurrences"] for r in tracked_text_hits),
        "entries": tracked_text_hits,
    }
    if canonical_root and canonical_root.is_dir():
        res["canonical_uroot"] = scan_tree_text(canonical_root)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--ref", default="origin/agent-5/fix11")
    ap.add_argument("--canonical-root", default=None)
    ap.add_argument("--canonical-elf", default=None)
    ap.add_argument("--tag-elf", default=None)
    ap.add_argument("--nm", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    ref = args.ref
    full = rev(repo, ref)
    if not full:
        print(f"cannot resolve {ref}", file=sys.stderr)
        return 2
    refs = {
        "declared": "5ad3c14a",
        "tag_35e15dee": "35e15dee",
        "main": "origin/main",
        "owner_agent5_fix11": ref,
    }
    result: dict[str, Any] = {
        "schema": "dg.ps4-fix11.agent6.h4-audit/1",
        "repo": str(repo),
        "owner_ref": ref,
        "owner_commit": full,
        "expected": EXPECTED,
    }
    result["source_pin"] = audit_source_pin(repo, refs)
    result["elf_wiring"] = audit_elf(
        Path(args.canonical_elf) if args.canonical_elf else None,
        Path(args.tag_elf) if args.tag_elf else None,
        args.nm,
    )
    tree = tree_paths(repo, full)
    lock_path = "analysis/packaging/release_inputs.lock.json"
    lock_bytes = read_blobs(repo, full, [lock_path]).get(lock_path)
    if lock_bytes is None:
        print("packaging lock missing at ref", file=sys.stderr)
        return 3
    lock = json.loads(lock_bytes.decode("utf-8"))
    canonical_root = Path(args.canonical_root).resolve() if args.canonical_root else None
    result["lock_audit"] = audit_lock(repo, full, lock_bytes, lock, canonical_root)
    result["host_paths"] = audit_host_paths(repo, full, lock, lock_bytes, canonical_root)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    # compact console summary
    sp = result["source_pin"]["ref_details"]
    print("== source pin ==")
    for n, d in sp.items():
        print(f"  {n:22s} {d['commit'][:12]} runtime_engine_files={len(d['runtime_engine_files'])} "
              f"refs_files={d['runtime_engine_ref_files']} refs_lines={d['runtime_engine_ref_lines']} "
              f"glsl={len(d['shader_sources'])} entry_ctor={d['ps4_entry_constructs_runtime_engine']}")
    ew = result["elf_wiring"]
    if "canonical" in ew:
        c = ew["canonical"]
        print(f"== canonical ELF == {c['bytes']} B {c['sha256']} RE_syms={c.get('runtime_engine_symbol_count')} "
              f"RE_strings={c['ascii_token_counts']['RuntimeEngine']}")
    if "tag" in ew:
        t = ew["tag"]
        print(f"== tag ELF == {t['bytes']} B {t['sha256']} RE_syms={t.get('runtime_engine_symbol_count')} "
              f"RE_strings={t['ascii_token_counts']['RuntimeEngine']}")
    la = result["lock_audit"]
    print(f"== lock == sha_match={la['lock_sha_matches_expected']} repo_blobs={la['repo_entries']['all_match_git_blobs']} "
          f"({la['repo_entries']['count']}) shaders={la['shader_entries']['count']} "
          f"manifest_ok={la['shader_entries']['manifest_sha_matches_git']}")
    if "canonical_comparison" in la:
        cc = la["canonical_comparison"]
        print(f"== lock vs canonical uroot == by_origin={cc['extras_vs_canonical']['by_origin']} "
              f"diffs={cc['extras_vs_canonical']['diff_count']} "
              f"equal_ignoring_source={cc['extras_vs_canonical']['diff_equal_ignoring_source']} "
              f"uncovered={len(cc['canonical_uncovered_by_lock_or_bundle'])}")
    hp = result["host_paths"]
    lh = hp["lock_repo_staged_host_paths"]
    print(f"== lock-staged repo host paths == payloads={lh['payloads']} occurrences={lh['host_path_occurrences']}")
    if "canonical_uroot" in hp:
        cu = hp["canonical_uroot"]
        print(f"== canonical uroot host paths == text_payloads={cu['text_payload_count']} "
              f"occurrences={cu['text_host_path_occurrences']} binary_payloads={cu['binary_payload_count']}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
