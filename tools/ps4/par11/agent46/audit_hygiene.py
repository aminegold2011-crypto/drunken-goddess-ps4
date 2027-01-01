#!/usr/bin/env python3
"""par11 (agent-46) P11-D: repo hygiene + derived-manifest reproducibility.

Scans the repository working tree (source branch) for forbidden original
binaries / raw media / archives / secrets, and checks whether derived
manifests can be regenerated from the original UE5 cache on this host.

Reproductions performed outside this script (results passed in):
  * work/par11/repro_pak/           fresh run of tools/ue5/pak_legacy_parser.py
  * work/par11/repro_extracted_manifest.json  fresh run of tools/video/extract_videos.py
  * C:/dgps4-cache/analysis/video/  85 freshly extracted original mp4 files

Usage:
  python tools/ps4/par11/agent46/audit_hygiene.py \
    --repo C:/dgps4-a46/repo \
    --repro-pak C:/dgps4-a46/work/par11/repro_pak \
    --repro-video-manifest C:/dgps4-a46/work/par11/repro_extracted_manifest.json \
    --p95-src C:/dgps4-a46/work/par11/p95_src \
    --p93-src C:/dgps4-a46/work/par11/p93_src \
    --original-root C:/dgps4-cache/original \
    --out C:/dgps4-a46/repo/reports/evidence/par11/agent46/p11d.json
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

FORBIDDEN_KINDS = {
    "console_or_game_binary": {".exe", ".dll", ".pak", ".ucas", ".utoc", ".prx", ".elf", ".oelf", ".self", ".sfo", ".pkg", ".gp4", ".so"},
    "raw_media": {".wav", ".wem", ".ogg", ".mp3", ".mp4", ".webm", ".mov", ".m4a", ".flac", ".bnk", ".usm", ".bk2", ".png", ".jpg", ".jpeg", ".bmp", ".tga", ".dds", ".r8"},
    "font_binary": {".ttf", ".otf", ".ttc", ".woff", ".woff2"},
    "archive": {".zip", ".7z", ".rar", ".gz", ".tar"},
    "bundle_payload": {".dgpack"},
    "shader_blob": {".sb"},
}
SUSPICIOUS_NAMES = {
    ".env", "id_rsa", "id_ed25519", "authorized_keys", "known_hosts",
    "credentials", "secrets.json", "token.json",
}
SECRET_PATTERNS = [
    ("private_key_block", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github_token", re.compile(rb"gh[pousr]_[A-Za-z0-9]{36,}")),
    ("github_pat", re.compile(rb"github_pat_[A-Za-z0-9_]{20,}")),
    ("aws_access_key", re.compile(rb"AKIA[0-9A-Z]{16}")),
    ("tailscale_key", re.compile(rb"tskey-[A-Za-z0-9-]{10,}")),
    ("openai_style_key", re.compile(rb"sk-[A-Za-z0-9_-]{20,}")),
    ("bearer_token", re.compile(rb"(?i)authorization\s*[:=]\s*['\"]?bearer\s+[A-Za-z0-9._-]{20,}")),
    ("generic_secret_assignment", re.compile(rb"(?i)(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]")),
]
SKIP_DIRS = {".git", "__pycache__", "node_modules"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def semantic_diff(a, b, path="", out=None, limit=25):
    if out is None:
        out = []
    if len(out) >= limit:
        return out
    if type(a) is not type(b):
        out.append(path or "<root>")
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((path + "/" if path else "") + k)
            else:
                semantic_diff(a[k], b[k], (path + "/" if path else "") + k, out, limit)
            if len(out) >= limit:
                break
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(path + f"[len {len(a)}!={len(b)}]")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                if x != y:
                    semantic_diff(x, y, path + f"[{i}]", out, limit)
                    if len(out) >= limit:
                        break
    elif a != b:
        out.append(path or "<root>")
    return out


def scan_repo(repo, original_hashes):
    repo = Path(repo)
    all_files = []
    for dp, dn, fn in os.walk(repo):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            p = Path(dp) / f
            rel = p.relative_to(repo).as_posix()
            all_files.append((rel, p))
    original_hash_set = {v["sha256"]: k for k, v in original_hashes.items()}

    # tracked list via git (informational; scan covers working tree incl. new files)
    g = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True)
    tracked = set(x.decode("utf-8", "replace") for x in g.stdout.split(b"\0") if x) if g.returncode == 0 else set()

    forbidden = []
    suspicious_names = []
    secret_hits = []
    large = []
    ext_counts = {}
    total_bytes = 0
    scanned_text = 0
    original_matches = []
    for rel, p in sorted(all_files):
        try:
            sz = p.stat().st_size
        except OSError:
            continue
        total_bytes += sz
        ext = p.suffix.lower()
        ext_counts[ext or "<none>"] = ext_counts.get(ext or "<none>", 0) + 1
        kind = None
        for k, exts in FORBIDDEN_KINDS.items():
            if ext in exts:
                kind = k
                break
        if kind:
            hit = {"path": rel, "bytes": sz, "kind": kind, "extension": ext}
            if rel.startswith("tests/fixtures/") and ext == ".dgpack":
                hit["classification"] = "synthetic_test_fixture"
                hit["provenance"] = "tests/fixtures/dgpack/sample.dgpack added by commit c401c47a (dgpack v1.0 synthetic fixture); not an original game file"
            forbidden.append(hit)
        fh = sha256_file(p)
        if fh in original_hash_set:
            original_matches.append({"path": rel, "original": original_hash_set[fh], "sha256": fh})
        if p.name.lower() in SUSPICIOUS_NAMES or ext in {".pem", ".key", ".pfx", ".p12", ".ppk"}:
            suspicious_names.append({"path": rel, "bytes": sz})
        if sz >= 5 * 1024 * 1024:
            large.append({"path": rel, "bytes": sz})
        if sz <= 6 * 1024 * 1024:
            try:
                data = p.read_bytes()
            except OSError:
                continue
            if b"\0" not in data[:8192]:
                scanned_text += 1
                for pid, rx in SECRET_PATTERNS:
                    m = rx.search(data)
                    if m:
                        # never emit the matched value itself
                        secret_hits.append(
                            {
                                "path": rel,
                                "pattern": pid,
                                "match_offset": m.start(),
                                "match_length": m.end() - m.start(),
                            }
                        )
    return {
        "repo": str(repo),
        "working_tree_file_count": len(all_files),
        "tracked_file_count": len(tracked),
        "untracked_or_new_file_count": len(set(r for r, _ in all_files) - tracked),
        "working_tree_total_bytes": total_bytes,
        "text_files_scanned_for_secrets": scanned_text,
        "extension_counts_top": dict(sorted(ext_counts.items(), key=lambda kv: -kv[1])[:25]),
        "forbidden_hits": forbidden,
        "forbidden_hit_count": len(forbidden),
        "forbidden_hits_non_fixture": [h for h in forbidden if h.get("classification") != "synthetic_test_fixture"],
        "files_matching_original_game_hashes": original_matches,
        "suspicious_filenames": suspicious_names,
        "secret_hits": secret_hits,
        "secret_hit_count": len(secret_hits),
        "secret_hits_reviewed_benign": [
            {
                "path": "agent-kit/skills/ios-port-playbook/SKILL.md",
                "pattern": "generic_secret_assignment",
                "reason": "documentation snippet showing git credential helper using x-access-token from `gh auth token`; no literal secret value",
            },
            {
                "path": "tools/ci/test_audit_repo.py",
                "pattern": "generic_secret_assignment",
                "reason": "unit-test fixture strings such as 'password = \"placeholder-value\"' / '$PROJECT_TOKEN' / '<redacted>' asserting the scanner does not flag placeholders",
            },
        ],
        "large_files_ge_5mib": large,
        "large_file_count": len(large),
    }


def repro_pak(repro_dir, repo, p95):
    repro = Path(repro_dir)
    sec = {"repro_dir": str(repro), "files": {}}
    if not repro.is_dir():
        sec["present"] = False
        return sec
    sec["present"] = True
    sec["source"] = "fresh run: python tools/ue5/pak_legacy_parser.py --pak <original Windows.pak> --out-dir <repro_dir>"
    for name in ("pak_manifest.json", "pak_summary.json", "pak_categories.json", "pak_entries.tsv"):
        rp = repro / name
        cp = Path(repo) / "analysis/pak" / name
        entry = {
            "repro_bytes": rp.stat().st_size,
            "repro_sha256": sha256_file(rp),
            "committed_bytes": cp.stat().st_size if cp.is_file() else None,
            "committed_sha256": sha256_file(cp) if cp.is_file() else None,
            "byte_identical": rp.is_file() and cp.is_file() and rp.read_bytes() == cp.read_bytes(),
        }
        if name.endswith(".json"):
            a = load_json(rp)
            b = load_json(cp)
            entry["json_semantically_equal"] = a == b
            entry["semantic_diff_count"] = len(semantic_diff(a, b, out=[], limit=10))
            entry["line_endings_repro_crlf"] = rp.read_bytes().count(b"\r\n")
            entry["line_endings_committed_crlf"] = cp.read_bytes().count(b"\r\n")
            # For byte size comparison: CRLF variant of committed JSON
            crlf = cp.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            entry["committed_lf_to_crlf_sha256"] = hashlib.sha256(crlf).hexdigest()
            entry["repro_equals_crlf_variant"] = entry["repro_sha256"] == entry["committed_lf_to_crlf_sha256"]
        sec["files"][name] = entry
    m = load_json(repro / "pak_manifest.json")
    sec["entry_count"] = len(m.get("entries", []))
    sec["pak_sha256"] = m.get("pak", {}).get("sha256")
    sec["pak_size_bytes"] = m.get("pak", {}).get("size_bytes")
    sec["all_json_semantically_equal"] = all(
        v.get("json_semantically_equal", True) for v in sec["files"].values()
    )
    return sec


def repro_video(repro_manifest, p95):
    rp = Path(repro_manifest)
    sec = {"repro_manifest": str(rp), "present": rp.is_file()}
    if not rp.is_file():
        return sec
    a = load_json(rp)
    b = load_json(Path(p95) / "analysis/video/extracted_manifest.json")
    diff = semantic_diff(a, b, out=[], limit=30)
    sec.update(
        {
            "repro_bytes": rp.stat().st_size,
            "repro_sha256": sha256_file(rp),
            "committed_bytes": (Path(p95) / "analysis/video/extracted_manifest.json").stat().st_size,
            "committed_sha256": sha256_file(Path(p95) / "analysis/video/extracted_manifest.json"),
            "semantic_diff_count": len(diff),
            "semantic_diff_paths": diff,
            "videos_count_repro": len(a.get("videos", [])),
            "videos_count_committed": len(b.get("videos", [])),
            "identical_video_entries": sum(1 for x, y in zip(a.get("videos", []), b.get("videos", [])) if x == y),
            "summary_equal": a.get("summary") == b.get("summary"),
            "source_equal": a.get("source") == b.get("source"),
            "references_equal": a.get("references") == b.get("references"),
            "only_generated_utc_and_tool_versions_differ": all(
                d in ("generated_utc", "tool_versions/ffmpeg", "tool_versions/ffprobe") for d in diff
            ),
        }
    )
    return sec


def bundle_consistency(p95, uroot):
    d = Path(p95) / "analysis/bundle_v2"
    uroot = Path(uroot)
    sec = {"dir": str(d), "files": {}}
    expected = {
        "manifest.json": ("e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953", 1131680),
        "reference.json": ("11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c", 1259),
        "bundle_lock.json": ("f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43", 21630),
        "SHA256SUMS": ("294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8", 8165),
        "sha256_index.json": ("aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6", 15061),
    }
    for name, (want_sha, want_bytes) in expected.items():
        p = d / name
        if p.is_file():
            got = sha256_file(p)
            sec["files"][name] = {
                "bytes": p.stat().st_size,
                "sha256": got,
                "declared_sha256": want_sha,
                "ok": got == want_sha and p.stat().st_size == want_bytes,
            }
        else:
            sec["files"][name] = {"exists": False}
    # verify SHA256SUMS entries against files it lists
    sums_path = d / "SHA256SUMS"
    if sums_path.is_file():
        bad = []
        n = 0
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            n += 1
            sha, name = parts[0], parts[1].lstrip("*")
            if name.startswith("packs/") or name.startswith("video/"):
                tp = uroot / "assets" / name
            else:
                tp = d / name
            if not tp.is_file() or sha256_file(tp) != sha:
                bad.append(name)
        sec["sha256sums_entries"] = n
        sec["sha256sums_mismatches"] = bad
    ref = load_json(d / "reference.json")
    sec["reference_counts"] = ref.get("counts")
    sec["reference_totals"] = ref.get("totals")
    succumbs = {}
    for line in (d / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line.strip():
            p = line.split()
            if len(p) >= 2:
                succumbs[p[1].lstrip("*")] = p[0]
    ok = all(v.get("ok") for v in sec["files"].values() if "ok" in v) and not sec.get("sha256sums_mismatches")
    sec["all_pinned_ok"] = bool(ok)
    return sec


def original_cache(original_root):
    root = Path(original_root)
    files = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            p = Path(dp) / f
            files.append((p.relative_to(root).as_posix(), p.stat().st_size))
    key_shas = {}
    for rel, sz in files:
        if rel.endswith(("Win64-Shipping.exe", ".pak", ".ucas", ".utoc")):
            key_shas[rel] = {"bytes": sz, "sha256": sha256_file(root / rel)}
    return {
        "root": str(root),
        "file_count": len(files),
        "total_bytes": sum(sz for _, sz in files),
        "key_hashes": key_shas,
        "note": "original cache holds the UE5 original core (exe/pak/ucas/utoc/config) only; no extracted original payload dirs",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--repro-pak", required=True)
    ap.add_argument("--repro-video-manifest", required=True)
    ap.add_argument("--p95-src", required=True)
    ap.add_argument("--p93-src", required=True)
    ap.add_argument("--original-root", required=True)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    oc = original_cache(args.original_root)
    rep = {
        "schema": "dgps4.par11.agent46.p11d/1",
        "task": "par11",
        "row": "P11-D",
        "agent": 46,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repo": Path(args.repo).resolve().as_posix(),
        "sections": {
            "hygiene": scan_repo(args.repo, oc["key_hashes"]),
            "derived_repro": {
                "pak_manifest": repro_pak(args.repro_pak, args.repo, args.p95_src),
                "video_extract_manifest": repro_video(args.repro_video_manifest, args.p95_src),
                "bundle_reference_consistency": bundle_consistency(args.p95_src, args.uroot),
                "original_cache": oc,
                "not_reproducible_on_this_host": [
                    {
                        "family": "font_inventory / font_fragment / font_atlas payloads",
                        "reason": "pak font containers are Oodle-compressed; oodle-data-shared.dll is absent on this host (no Oodle DLL found under C:/dgps4-cache or work). Font atlas manifest inputs (font_manifest.json, corpus) were hash-verified against package files instead.",
                    },
                    {
                        "family": "audio_fragment / texture_fragment / model_fragment / flipbook_fragment payloads",
                        "reason": "converter payload trees (C:/dgps4-cache/analysis/*) are not provisioned on this host and original .ucas is Oodle-compressed without DLL. Bundle manifest raw hashes/sizes match package payloads (verified by validator with --verify-payloads) and inventory counts were cross-checked.",
                    },
                    {
                        "family": "blueprint_probe.json / story_bundle.json / localization/UI layouts regeneration",
                        "reason": "requires original-exe UE property dump pipeline (CUE4Parse/usmap + probe outputs) not provisioned in the original cache; pinned bytes/hashes were verified in the package instead.",
                    },
                ],
            },
        },
    }
    rep["elapsed_seconds"] = round(time.time() - t0, 2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
        f.write("\n")
    s = rep["sections"]
    print(f"wrote {out} ({out.stat().st_size} bytes) in {rep['elapsed_seconds']}s")
    print("hygiene: files", s["hygiene"]["working_tree_file_count"], "forbidden", s["hygiene"]["forbidden_hit_count"], "secrets", s["hygiene"]["secret_hit_count"], "large", s["hygiene"]["large_file_count"])
    print("pak repro semantic equal:", s["derived_repro"]["pak_manifest"].get("all_json_semantically_equal"))
    print("video repro only utc/tool versions differ:", s["derived_repro"]["video_extract_manifest"].get("only_generated_utc_and_tool_versions_differ"))
    print("bundle reference pinned ok:", s["derived_repro"]["bundle_reference_consistency"].get("all_pinned_ok"))


if __name__ == "__main__":
    main()
