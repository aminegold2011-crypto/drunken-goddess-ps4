#!/usr/bin/env python3
"""p95 helper (agent-23): provenance / reproducibility audit of the v2.1 release tag.

Read-only, deterministic, stdlib-only. Verifies the published ps4-fake-pkg-v2.1
release tag tree against the source commit it declares and against the canonical
single-file PKG metadata, and checks whether the exact final-gate commands can
run on the tagged release tree.

Usage:
  python audit_v21_tag_provenance_agent23.py --repo <git repo> --out <json> \
      [--tag ps4-fake-pkg-v2.1] [--candidate 393df311] \
      [--original-cache C:\\dgps4-cache\\original]

Exit codes: 0 = audit ran and no provenance defect found (all invariants ok);
1 = audit ran and at least one provenance/reproducibility defect found;
2 = usage/IO/git error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p95.agent23.v21-tag-provenance-audit.v1"

DECLARED = {
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "pkg_bytes": 2784952320,
    "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "elf_bytes": 8561560,
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "prepared_manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "prepared_manifest_bytes": 292017,
    "stale_action_manifest_sha256": "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab",
    "stale_action_manifest_bytes": 165744,
    "source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967",
}

META_FILES = {
    "SHA256SUMS.txt",
    "build-info.txt",
    "reproduce.sh",
    "release-manifest.json",
    "package-report.json",
}

LIST_GATE_TOOLS = [
    "tools/ps4/release_gate/release_gate.py",
    "tools/ci/release_truth_gate.py",
    "tools/ci/check_wave5_no_placeholders.py",
    "tools/ps4/release_gate/verify_p30_release.py",
    "tools/ps4/release_gate/verify_p29.py",
    "analysis/release_gate/final/components.json",
    "analysis/release_gate/final/evidence_manifest.json",
    "analysis/release_gate/final_verdict.json",
]

KEY_SLICE_PATHS = [
    "src/gameplay/fam_skill_runtime.cpp",          # p87
    "src/gameplay/fam_skill_runtime_data.inc",     # p87
    "src/gameplay/native_script_effects.cpp",      # recovered gameplay
    "src/gameplay/game_menu_flow.cpp",             # recovered gameplay
    "src/ps4_app/runtime_engine.cpp",              # p28/p91 runtime
    "src/boot_harness/boot_harness.cpp",           # boot harness
    "src/playthrough/playthrough.cpp",             # full playthrough
    "src/event_runtime/src/trace_harness.cpp",     # event script trace
    "reports/tasks/p28.md",
    "reports/tasks/p85.md",
    "reports/tasks/p87.md",
    "reports/tasks/p88.md",
    "reports/tasks/p90.md",
    "reports/tasks/p91.md",
    "reports/tasks/p92.md",
    "analysis/video/prepared_movies_manifest.json",
    "analysis/bundle_v2/manifest.json",
]

ORIG_PINS = {
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe": (151393064, "9c657b78"),
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak": (592471391, "5ce71aed"),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args: str, binary: bool = False):
    p = subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed rc={p.returncode}: "
                           f"{p.stderr.decode('utf-8', 'replace')[:400]}")
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")


def git_ok(repo: Path, *args: str) -> bool:
    p = subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    return p.returncode == 0


def blob(repo: Path, rev: str, path: str):
    p = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        return None
    return p.stdout


def exists(repo: Path, rev: str, path: str) -> bool:
    return git_ok(repo, "cat-file", "-e", f"{rev}:{path}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tag", default="ps4-fake-pkg-v2.1")
    ap.add_argument("--candidate", default="393df311")
    ap.add_argument("--original-cache", default=r"C:\dgps4-cache\original")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    try:
        tag_sha = git(repo, "rev-parse", args.tag + "^{commit}").strip()
        tag_info = git(repo, "show", "-s", "--format=%ci%x09%an%x09%s", tag_sha).strip()
        src_sha = git(repo, "rev-parse", "5ad3c14a").strip()
        cand_sha = git(repo, "rev-parse", args.candidate).strip()
        add("tag.commit", tag_sha == "35e15deebadc136b9ad76ed51be3d407c6d2afa2",
            {"tag": args.tag, "commit": tag_sha, "info": tag_info})
        add("source_commit.pin", src_sha == DECLARED["source_commit"],
            {"resolved": src_sha, "declared": DECLARED["source_commit"]})
        add("candidate.commit", cand_sha.startswith("393df311"),
            {"candidate": args.candidate, "commit": cand_sha})

        # --- declared delivery metadata on the tag tree
        fd_raw = blob(repo, tag_sha, "reports/evidence/p93/final_delivery.json")
        fd = json.loads(fd_raw.decode("utf-8")) if fd_raw else {}
        add("tag.final_delivery.present", fd_raw is not None,
            {"bytes": len(fd_raw) if fd_raw else 0,
             "sha256": sha256_bytes(fd_raw) if fd_raw else None})
        add("tag.final_delivery.artifact_pins",
            fd.get("sha256") == DECLARED["pkg_sha256"]
            and fd.get("size") == DECLARED["pkg_bytes"]
            and fd.get("embedded_elf_sha256") == DECLARED["elf_sha256"]
            and fd.get("prepared_movies_manifest_sha256") == DECLARED["prepared_manifest_sha256"]
            and fd.get("source_commit") == DECLARED["source_commit"]
            and fd.get("release_tag") == args.tag,
            {k: fd.get(k) for k in ("sha256", "size", "bytes", "md5", "embedded_elf_sha256",
                                     "embedded_eboot_sha256", "prepared_movies_manifest_sha256",
                                     "source_commit", "release_tag", "single_file",
                                     "extra_asset_file_count", "downloadPage")})
        add("tag.final_delivery.declares_source_5ad3c14a",
            fd.get("source_commit") == src_sha,
            {"source_commit_field": fd.get("source_commit"), "resolved_5ad3c14a": src_sha})

        # --- ancestry / tree equivalence (the core provenance check)
        src_in_tag = git_ok(repo, "merge-base", "--is-ancestor", src_sha, tag_sha)
        tag_in_src = git_ok(repo, "merge-base", "--is-ancestor", tag_sha, src_sha)
        src_in_cand = git_ok(repo, "merge-base", "--is-ancestor", src_sha, cand_sha)
        tag_in_cand = git_ok(repo, "merge-base", "--is-ancestor", tag_sha, cand_sha)
        mb = git(repo, "merge-base", src_sha, tag_sha).strip()
        mb_info = git(repo, "show", "-s", "--format=%ci %s", mb).strip()
        add("provenance.declared_source_is_ancestor_of_tag", src_in_tag,
            {"declared_source": src_sha, "tag": tag_sha,
             "is_ancestor": src_in_tag, "reverse_is_ancestor": tag_in_src,
             "merge_base": mb, "merge_base_info": mb_info,
             "declared_source_is_ancestor_of_candidate": src_in_cand,
             "tag_is_ancestor_of_candidate": tag_in_cand})

        ns = git(repo, "diff", "--name-status", src_sha, tag_sha).splitlines()
        counts = {"A": 0, "D": 0, "M": 0, "R": 0, "other": 0}
        only_in_src, only_in_tag, modified = [], [], []
        top = {}
        for line in ns:
            if not line.strip():
                continue
            parts = line.split("\t")
            st = parts[0][0]
            if st in ("A", "D", "M"):
                counts[st] += 1
            elif st == "R":
                counts["R"] += 1
            else:
                counts["other"] += 1
            p = parts[-1]
            t = p.split("/", 1)[0]
            top[t] = top.get(t, 0) + 1
            if st == "D":
                only_in_src.append(p)
            elif st == "A":
                only_in_tag.append(p)
            elif st == "M":
                modified.append(p)
        numstat = git(repo, "diff", "--numstat", src_sha, tag_sha).splitlines()
        ins = dels = 0
        for line in numstat:
            a, b, *_ = line.split("\t")
            ins += int(a) if a.isdigit() else 0
            dels += int(b) if b.isdigit() else 0
        src_ns = [l for l in ns if "\tsrc/" in l]
        src_counts = {"A": 0, "D": 0, "M": 0, "other": 0}
        src_del, src_mod = [], []
        for line in src_ns:
            st = line.split("\t")[0][0]
            p = line.split("\t")[-1]
            if st in ("A", "D", "M"):
                src_counts[st] += 1
            else:
                src_counts["other"] += 1
            if st == "D":
                src_del.append(p)
            elif st == "M":
                src_mod.append(p)
        add("tree.tag_equals_declared_source", len(ns) == 0,
            {"changed_paths": len(ns), "counts": counts, "insertions": ins,
             "deletions": dels, "top_level": dict(sorted(top.items())),
             "src_counts": src_counts, "src_deleted": len(src_del),
             "src_modified": len(src_mod),
             "sample_src_deleted": sorted(src_del)[:25],
             "sample_modified": sorted(modified)[:15]})

        missing_keys = [p for p in KEY_SLICE_PATHS if not exists(repo, tag_sha, p)]
        present_src = [p for p in KEY_SLICE_PATHS if exists(repo, src_sha, p)]
        add("tree.tag_contains_declared_slices",
            not [p for p in missing_keys if p in present_src],
            {"missing_in_tag_but_present_in_source": [p for p in missing_keys if p in present_src],
             "present_in_tag": [p for p in KEY_SLICE_PATHS if p not in missing_keys],
             "missing_in_source": [p for p in KEY_SLICE_PATHS if p not in present_src]})

        # --- gate tooling on the release tag
        gate = {}
        for p in LIST_GATE_TOOLS:
            b = blob(repo, tag_sha, p)
            s = blob(repo, src_sha, p)
            gate[p] = {"in_tag": b is not None,
                       "tag_sha256": sha256_bytes(b) if b is not None else None,
                       "in_source": s is not None,
                       "source_sha256": sha256_bytes(s) if s is not None else None}
        add("tag.gate_tools_present",
            all(v["in_tag"] for v in gate.values()),
            gate)

        # --- staged prepared movies manifest (repository default) vs declared embedded manifest
        man = {}
        for label, rev in (("source_5ad3c14a", src_sha), ("tag_35e15dee", tag_sha),
                           ("candidate_393df311", cand_sha)):
            b = blob(repo, rev, "analysis/video/prepared_movies_manifest.json")
            if b is None:
                man[label] = {"present": False}
                continue
            h = sha256_bytes(b)
            man[label] = {"present": True, "bytes": len(b), "sha256": h,
                          "is_declared_uniform720": h == DECLARED["prepared_manifest_sha256"],
                          "is_stale_action_manifest": h == DECLARED["stale_action_manifest_sha256"]}
        add("tree.prepared_manifest_matches_embedded",
            all(v.get("is_declared_uniform720") for v in man.values()),
            {"declared_embedded_sha256": DECLARED["prepared_manifest_sha256"],
             "declared_embedded_bytes": DECLARED["prepared_manifest_bytes"],
             "repo_defaults": man})

        # --- release metadata consistency (committed files are hash-covered)
        meta_dir = "reports/evidence/p93/release_metadata"
        sums_raw = blob(repo, tag_sha, f"{meta_dir}/SHA256SUMS.txt")
        sums = {}
        if sums_raw:
            for line in sums_raw.decode("utf-8", "replace").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                h, name = line.split(None, 1)
                sums[name.strip()] = h
        meta = {}
        for name in sorted(META_FILES):
            b = blob(repo, tag_sha, f"{meta_dir}/{name}")
            meta[name] = {"present": b is not None,
                          "bytes": len(b) if b is not None else None,
                          "sha256": sha256_bytes(b) if b is not None else None}
        rel_ok = all(meta[n]["present"] and n in sums and sums[n] == meta[n]["sha256"]
                     for n in META_FILES - {"SHA256SUMS.txt"})
        pkg_name = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
        add("tag.release_metadata_self_consistent",
            rel_ok and sums.get(pkg_name) == DECLARED["pkg_sha256"],
            {"metadata": meta, "sums": sums,
             "pkg_entry_in_sums": sums.get(pkg_name) == DECLARED["pkg_sha256"],
             "pkg_file_committed": False,
             "note": ".pkg itself is not committed (hosted on gofile); its bytes are verified "
                     "by fresh-download verifiers, not by this offline audit"})

        bi_raw = blob(repo, tag_sha, f"{meta_dir}/build-info.txt")
        bi = {}
        if bi_raw:
            for line in bi_raw.decode("utf-8", "replace").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    bi[k.strip()] = v.strip()
        rep_raw = blob(repo, tag_sha, f"{meta_dir}/reproduce.sh")
        rep_txt = rep_raw.decode("utf-8", "replace") if rep_raw else ""
        a30_keys = {k: v for k, v in bi.items() if "dgps4-a30" in v or v.startswith("/c/")}
        rep_a30 = rep_txt.count("dgps4-a30")
        defaults = {}
        for var in ("PS4_SHADER_DIR", "PS4_PREPARED_MOVIES_MANIFEST", "PS4_BUNDLE_DIR"):
            for line in rep_txt.splitlines():
                if line.strip().startswith(f"export {var}=") or line.strip().startswith(f": \"${{{var}"):
                    defaults[var] = line.strip()[:220]
                    break
        bi_ok = (bi.get("pkg_sha256") == DECLARED["pkg_sha256"]
                 and bi.get("pkg_bytes") == str(DECLARED["pkg_bytes"])
                 and bi.get("elf_sha256") == DECLARED["elf_sha256"]
                 and bi.get("elf_bytes") == str(DECLARED["elf_bytes"])
                 and bi.get("eboot_sha256") == DECLARED["eboot_sha256"]
                 and bi.get("split_release") == "0"
                 and bi.get("extra_file_count") == "321"
                 and bi.get("prepared_movies_manifest_sha256") == DECLARED["prepared_manifest_sha256"]
                 and bi.get("packaging") == "ok")
        add("tag.build_info_artifact_pins",
            bi_ok,
            {"pkg_sha256": bi.get("pkg_sha256"), "pkg_bytes": bi.get("pkg_bytes"),
             "elf_sha256": bi.get("elf_sha256"), "elf_bytes": bi.get("elf_bytes"),
             "eboot_sha256": bi.get("eboot_sha256"), "split_release": bi.get("split_release"),
             "extra_file_count": bi.get("extra_file_count"),
             "prepared_movies_manifest": bi.get("prepared_movies_manifest"),
             "prepared_movies_manifest_sha256": bi.get("prepared_movies_manifest_sha256"),
             "packaging": bi.get("packaging")})

        pkg_report_sha_actual = meta.get("package-report.json", {}).get("sha256")
        add("tag.build_info_pkg_report_sha_key_truthful",
            bi.get("pkg_report_sha256") == pkg_report_sha_actual,
            {"build_info.pkg_report_sha256": bi.get("pkg_report_sha256"),
             "actual_package_report_sha256": pkg_report_sha_actual,
             "actual_pkg_sha256": DECLARED["pkg_sha256"],
             "note": "key name says pkg_report_sha256 but value equals the PKG sha256"})

        try:
            pr = json.loads((blob(repo, tag_sha, f"{meta_dir}/package-report.json") or b"{}").decode("utf-8"))
            staging = pr.get("staging", {}) if isinstance(pr, dict) else {}
            manifest_entries = []
            external_sources = []
            for group in ("assets", "extras", "files"):
                for ent in staging.get(group, []) or []:
                    if not isinstance(ent, dict):
                        continue
                    path = str(ent.get("path", ""))
                    if "prepared_movies_manifest" in path:
                        manifest_entries.append({"group": group, "path": path,
                                                 "sha256": ent.get("sha256"),
                                                 "bytes": ent.get("bytes")})
                    src = str(ent.get("source", ""))
                    if "dgps4-a30" in src or re.search(r"[A-Za-z]:[/\\]", src):
                        external_sources.append({"group": group, "path": path, "source": src})
            manifest_shas = sorted({e["sha256"] for e in manifest_entries})
            pr_summary = {
                "status": pr.get("status"),
                "extra_asset_file_count": pr.get("extra_asset_file_count"),
                "extra_asset_total_bytes": pr.get("extra_asset_total_bytes"),
                "app_elf_sha256": (pr.get("app") or {}).get("elf", {}).get("sha256"),
                "app_eboot_sha256": (pr.get("app") or {}).get("eboot", {}).get("sha256"),
                "package_sha256": (pr.get("package") or {}).get("sha256"),
                "package_bytes": (pr.get("package") or {}).get("bytes"),
                "prepared_manifest_entries": manifest_entries,
                "prepared_manifest_sha256_set": manifest_shas,
                "external_source_paths_count": len(external_sources),
                "external_source_paths_sample": external_sources[:6],
            }
        except Exception as exc:  # noqa: BLE001
            pr_summary = {"error": str(exc)}
        add("tag.package_report_matches_embedded_manifest",
            pr_summary.get("status") == "ok"
            and pr_summary.get("prepared_manifest_sha256_set") == [DECLARED["prepared_manifest_sha256"]]
            and pr_summary.get("app_elf_sha256") == DECLARED["elf_sha256"]
            and pr_summary.get("app_eboot_sha256") == DECLARED["eboot_sha256"]
            and pr_summary.get("package_sha256") == DECLARED["pkg_sha256"],
            pr_summary)

        add("tag.reproduce_defaults_self_contained",
            rep_a30 == 0 and not a30_keys and all("dgps4-a30" not in v for v in defaults.values()),
            {"build_info_external_path_keys": a30_keys,
             "reproduce_sh_dgps4_a30_occurrences": rep_a30,
             "reproduce_export_defaults": defaults,
             "build_info_toolchain_root": bi.get("toolchain_root"),
             "build_info_bundle_dir": bi.get("bundle_dir"),
             "build_info_shader_dir": bi.get("shader_dir"),
             "build_info_extra_file_list": bi.get("extra_file_list"),
             "note": "reproduce.sh only replays on agent-30's VM unless the external "
                     "dgps4-a30 paths exist; a clean checkout rebuild falls back to the "
                     "stale in-tree analysis/video/prepared_movies_manifest.json if it "
                     "does not pass PS4_PREPARED_MOVIES_MANIFEST"})

        # --- p93 report claims on the tag
        rep93 = blob(repo, tag_sha, "reports/tasks/p93.md")
        rep93_txt = rep93.decode("utf-8", "replace") if rep93 else ""
        add("tag.p93_report_claims_source_5ad3c14a",
            "5ad3c14a" in rep93_txt and src_in_tag,
            {"report_bytes": len(rep93) if rep93 else 0,
             "report_sha256": sha256_bytes(rep93) if rep93 else None,
             "mentions_5ad3c14a": "5ad3c14a" in rep93_txt,
             "mentions_clean_git_archive_rebuild": "git-archive rebuild" in rep93_txt,
             "declared_source_is_ancestor_of_tag": src_in_tag,
             "note": "p93 report claims the embedded ELF is a clean git-archive rebuild of "
                     "source commit 5ad3c14a, but the tag tree does not contain that commit "
                     "and differs from it in src/tests/tools/data"})

        # --- original game pins (per-runner cache; never committed)
        orig = {}
        cache = Path(args.original_cache)
        for rel, (size, prefix) in ORIG_PINS.items():
            p = cache / rel
            if not p.is_file():
                orig[rel] = {"present": False, "path": str(p)}
                continue
            h = hashlib.sha256()
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            orig[rel] = {"present": True, "bytes": p.stat().st_size,
                         "sha256": h.hexdigest(),
                         "matches_pin": p.stat().st_size == size and h.hexdigest().startswith(prefix)}
        add("original.pins",
            all(v.get("matches_pin") for v in orig.values()),
            orig)

    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    failed = [c["id"] for c in checks if not c["ok"]]
    result = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "tool": "tools/ps4/p95/agent23/audit_v21_tag_provenance_agent23.py",
        "repo": str(repo),
        "tag": args.tag,
        "tag_commit": tag_sha,
        "candidate": cand_sha,
        "declared": DECLARED,
        "checks": checks,
        "summary": {"total": len(checks), "ok": len(checks) - len(failed),
                    "failed": len(failed), "failed_ids": failed,
                    "verdict": "PASS" if not failed else "PROVENANCE_DEFECTS"},
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(f"verdict={result['summary']['verdict']} ok={result['summary']['ok']}/{len(checks)} "
          f"failed={failed}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
